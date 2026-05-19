"""
压缩引擎测试模块

测试Compressor类的各项功能：填充词去除、重复检测、格式压缩、代码块保护。
"""

import pytest

from llmcompress_proxy.compressor import Compressor, CompressionResult
from llmcompress_proxy.config import CompressionLevel


class TestFillerRemoval:
    """填充词去除测试"""

    def test_remove_basic_filler_words(self) -> None:
        """测试基本填充词去除"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Basically, the answer is 42."
        result = compressor.compress(text)
        assert "basically" not in result.compressed_text.lower()
        assert "42" in result.compressed_text

    def test_remove_essentially(self) -> None:
        """测试去除'essentially'"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Essentially, this is a simple concept."
        result = compressor.compress(text)
        assert "essentially" not in result.compressed_text.lower()
        assert "simple concept" in result.compressed_text

    def test_remove_actually(self) -> None:
        """测试去除'actually'"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Actually, the result shows improvement."
        result = compressor.compress(text)
        assert "actually" not in result.compressed_text.lower()
        assert "result" in result.compressed_text

    def test_remove_in_fact(self) -> None:
        """测试去除'in fact'"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "In fact, the data supports this conclusion."
        result = compressor.compress(text)
        assert "in fact" not in result.compressed_text.lower()
        assert "data" in result.compressed_text

    def test_remove_long_filler_phrase(self) -> None:
        """测试去除长填充词组"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "It is important to note that the system works correctly."
        result = compressor.compress(text)
        assert "it is important to note that" not in result.compressed_text.lower()
        assert "system works correctly" in result.compressed_text

    def test_remove_as_you_can_see(self) -> None:
        """测试去除'as you can see'"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "As you can see, the graph shows an upward trend."
        result = compressor.compress(text)
        assert "as you can see" not in result.compressed_text.lower()
        assert "graph" in result.compressed_text

    def test_remove_it_is_worth_noting(self) -> None:
        """测试去除'it's worth noting that'"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "It's worth noting that the performance improved."
        result = compressor.compress(text)
        assert "worth noting" not in result.compressed_text.lower()
        assert "performance improved" in result.compressed_text

    def test_multiple_filler_words(self) -> None:
        """测试去除多个填充词"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Basically, it is important to note that actually the system works fine."
        result = compressor.compress(text)
        assert "basically" not in result.compressed_text.lower()
        assert "important to note" not in result.compressed_text.lower()
        assert "actually" not in result.compressed_text.lower()
        assert "system works fine" in result.compressed_text

    def test_no_filler_words_unchanged(self) -> None:
        """测试不含填充词的文本不变"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "The quick brown fox jumps over the lazy dog."
        result = compressor.compress(text)
        assert result.compressed_text == text

    def test_empty_text(self) -> None:
        """测试空文本"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        result = compressor.compress("")
        assert result.compressed_text == ""
        assert result.reduction_ratio == 0.0

    def test_whitespace_only(self) -> None:
        """测试纯空白文本"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        result = compressor.compress("   \n\t  ")
        assert result.compressed_text.strip() == ""


class TestDuplicateDetection:
    """重复检测测试"""

    def test_remove_duplicate_sentences(self) -> None:
        """测试去除重复句子"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "The system is very fast. The system is very fast. It handles many requests."
        result = compressor.compress(text)
        # 重复句子应该被去除
        assert result.compressed_text.count("The system is very fast") <= 1

    def test_similar_sentences_detected(self) -> None:
        """测试相似句子检测"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "The algorithm processes data quickly. The algorithm processes data quickly and efficiently. It is great."
        result = compressor.compress(text)
        # 高相似度句子应该被去除（字符级Jaccard相似度 > 0.8）
        assert result.compressed_text.count("The algorithm processes data") <= 1

    def test_no_false_positive_duplicates(self) -> None:
        """测试不误判不同句子为重复"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Cats are small animals. Dogs are large animals. Birds can fly."
        result = compressor.compress(text)
        # 这些句子不应该被误判为重复
        assert "Cats" in result.compressed_text
        assert "Dogs" in result.compressed_text
        assert "Birds" in result.compressed_text

    def test_light_level_no_duplicate_detection(self) -> None:
        """测试轻量级不启用重复检测"""
        compressor = Compressor(CompressionLevel.LIGHT)
        text = "This is a test. This is a test. Another sentence."
        result = compressor.compress(text)
        # LIGHT级别不启用重复检测，但填充词仍然去除
        # 这两个句子完全相同，字符级相似度很高
        # LIGHT级别不做重复检测，保留原文结构
        assert "This is a test" in result.compressed_text


class TestFormatCompression:
    """格式压缩测试"""

    def test_remove_extra_blank_lines(self) -> None:
        """测试去除多余空行"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Line 1.\n\n\n\n\nLine 2."
        result = compressor.compress(text)
        # 最多保留1个空行
        assert "\n\n\n" not in result.compressed_text

    def test_remove_trailing_whitespace(self) -> None:
        """测试去除行尾空白"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Hello world.   \nSecond line.  \n"
        result = compressor.compress(text)
        for line in result.compressed_text.split('\n'):
            assert line == line.rstrip()

    def test_compress_redundant_markdown(self) -> None:
        """测试压缩Markdown冗余格式"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Normal text ***bold*** more text"
        result = compressor.compress(text)
        assert "***" not in result.compressed_text

    def test_remove_repeated_punctuation(self) -> None:
        """测试去除重复标点"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "This is amazing!!!"
        result = compressor.compress(text)
        assert "!!!" not in result.compressed_text
        assert "!" in result.compressed_text


class TestCodeBlockProtection:
    """代码块保护测试"""

    def test_fenced_code_block_preserved(self) -> None:
        """测试围栏代码块不被压缩"""
        compressor = Compressor(CompressionLevel.AGGRESSIVE)
        text = 'Basically, here is the code:\n```python\nprint("Basically, hello world")\n```\nThe end.'
        result = compressor.compress(text)
        # 代码块内容应该保留原样
        assert 'print("Basically, hello world")' in result.compressed_text
        # 代码块外的填充词应该被去除（检查代码块外的部分）
        lines = result.compressed_text.split('\n')
        non_code_lines = [l for l in lines if not l.strip().startswith('print') and '```' not in l]
        non_code_text = ' '.join(non_code_lines).lower()
        assert "basically" not in non_code_text
        assert "here is the code" in non_code_text

    def test_indented_code_block_preserved(self) -> None:
        """测试缩进代码块不被压缩"""
        compressor = Compressor(CompressionLevel.AGGRESSIVE)
        text = 'Some text.\n\n    def hello():\n        basically = True\n        return basically\n\nMore text.'
        result = compressor.compress(text)
        # 缩进代码块应该保留
        assert "basically = True" in result.compressed_text

    def test_multiple_code_blocks(self) -> None:
        """测试多个代码块保护"""
        compressor = Compressor(CompressionLevel.AGGRESSIVE)
        text = 'First:\n```js\nconst x = basically(1);\n```\nSecond:\n```py\ny = actually(2)\n```\nEnd.'
        result = compressor.compress(text)
        assert 'const x = basically(1)' in result.compressed_text
        assert 'y = actually(2)' in result.compressed_text


class TestCompressionLevels:
    """压缩级别测试"""

    def test_light_level(self) -> None:
        """测试轻量级压缩"""
        compressor = Compressor(CompressionLevel.LIGHT)
        text = "Basically, the answer is essentially 42."
        result = compressor.compress(text)
        # LIGHT级别应该去除填充词
        assert "basically" not in result.compressed_text.lower()
        assert "essentially" not in result.compressed_text.lower()

    def test_medium_level(self) -> None:
        """测试中等压缩"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Basically, the answer is 42. The answer is 42. This is clear."
        result = compressor.compress(text)
        # MEDIUM级别应该去除填充词和重复
        assert "basically" not in result.compressed_text.lower()

    def test_aggressive_level(self) -> None:
        """测试激进压缩"""
        compressor = Compressor(CompressionLevel.AGGRESSIVE)
        text = "Just basically the answer is actually 42."
        result = compressor.compress(text)
        # AGGRESSIVE级别应该去除更多填充词
        assert "basically" not in result.compressed_text.lower()
        assert "actually" not in result.compressed_text.lower()

    def test_max_level(self) -> None:
        """测试最大压缩"""
        compressor = Compressor(CompressionLevel.MAX)
        text = "Well, so basically the answer is just actually 42."
        result = compressor.compress(text)
        # MAX级别应该去除最多的填充词
        assert "well" not in result.compressed_text.lower()
        assert "basically" not in result.compressed_text.lower()
        assert "actually" not in result.compressed_text.lower()

    def test_compression_result_structure(self) -> None:
        """测试压缩结果数据结构"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Basically, hello world."
        result = compressor.compress(text)
        assert isinstance(result, CompressionResult)
        assert hasattr(result, 'original_text')
        assert hasattr(result, 'compressed_text')
        assert hasattr(result, 'original_length')
        assert hasattr(result, 'compressed_length')
        assert hasattr(result, 'reduction_ratio')
        assert result.original_length > 0
        assert result.compressed_length <= result.original_length
        assert 0.0 <= result.reduction_ratio <= 1.0


class TestEdgeCases:
    """边界情况测试"""

    def test_chinese_text(self) -> None:
        """测试中文文本"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "这是一个测试文本。这是一个测试文本。另一个句子。"
        result = compressor.compress(text)
        # 重复的中文句子应该被检测到（字符级相似度）
        assert result.compressed_text.count("这是一个测试文本") <= 1

    def test_mixed_language(self) -> None:
        """测试中英混合文本"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Basically, 这是一个important的note。"
        result = compressor.compress(text)
        assert "basically" not in result.compressed_text.lower()

    def test_very_long_text(self) -> None:
        """测试长文本"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        # 生成较长的重复文本
        text = "Basically, " + "this is a sentence. " * 100
        result = compressor.compress(text)
        assert result.compressed_length < result.original_length

    def test_special_characters(self) -> None:
        """测试特殊字符"""
        compressor = Compressor(CompressionLevel.MEDIUM)
        text = "Hello <world> & [friends] (test) {data}."
        result = compressor.compress(text)
        assert "<world>" in result.compressed_text
        assert "[friends]" in result.compressed_text
