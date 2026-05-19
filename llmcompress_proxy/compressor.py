"""
智能压缩引擎模块

提供LLM输出文本的智能压缩功能，包括：
- 填充词去除
- 重复检测与去除
- 格式压缩
- 代码块保护
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .config import CompressionLevel


@dataclass
class CompressionResult:
    """压缩结果

    Attributes:
        original_text: 原始文本
        compressed_text: 压缩后文本
        original_length: 原始文本长度
        compressed_length: 压缩后文本长度
        reduction_ratio: 压缩率 (0-1)
    """
    original_text: str
    compressed_text: str
    original_length: int
    compressed_length: int
    reduction_ratio: float


class Compressor:
    """智能压缩引擎

    对LLM输出文本进行多层次的智能压缩，包括填充词去除、
    重复检测、格式压缩等。支持多种压缩级别。

    使用示例:
        compressor = Compressor(CompressionLevel.MEDIUM)
        result = compressor.compress("Basically, the answer is 42.")
        print(result.compressed_text)  # "The answer is 42."
    """

    # 核心填充词组 - 所有级别都使用
    CORE_FILLER_PHRASES: list[str] = [
        # 长填充词组（优先匹配）
        "it is important to note that",
        "it's important to note that",
        "it is worth noting that",
        "it's worth noting that",
        "it should be noted that",
        "it's worth mentioning that",
        "as a matter of fact",
        "for the most part",
        "in order to",
        "as you can see",
        "as we can see",
        "it goes without saying that",
        "at the end of the day",
        "when it comes to",
        "in the context of",
        "with regard to",
        "with regards to",
        "in terms of",
        "on the other hand",
        "first of all",
        "as a result",
        "in addition to",
        "due to the fact that",
        "the fact that",
        "in this case",
        "in other words",
        "that being said",
        "having said that",
        "needless to say",
        "it is clear that",
        "it's clear that",
        "it is evident that",
        "it's evident that",
        "it is obvious that",
        "it's obvious that",
        # 中等长度填充词组
        "in fact",
        "of course",
        "as well",
        "in short",
        "in brief",
        "in summary",
        "to sum up",
        "in conclusion",
        "to begin with",
        "to start with",
        "moving on",
        "moving forward",
        "going forward",
        "at any rate",
        "in any case",
        "in either case",
        # 核心单词级填充词
        "basically",
        "essentially",
        "fundamentally",
        "actually",
        "literally",
        "honestly",
        "certainly",
        "obviously",
        "clearly",
        "notably",
        "importantly",
        "interestingly",
        "significantly",
        "specifically",
        "particularly",
        "anyway",
        "anyhow",
    ]

    # 激进填充词 - 仅在AGGRESSIVE和MAX级别使用
    AGGRESSIVE_FILLER_PHRASES: list[str] = [
        "simply",
        "just",
        "really",
        "very",
        "quite",
        "rather",
        "somewhat",
        "indeed",
        "well",
        "so",
        "now",
        "right",
        "sure",
        "yeah",
        "yes",
        "okay",
        "ok",
    ]

    def __init__(self, level: CompressionLevel = CompressionLevel.MEDIUM) -> None:
        """初始化压缩引擎

        Args:
            level: 压缩级别，默认为MEDIUM
        """
        self.level = level

        # 根据级别选择填充词
        phrases = list(self.CORE_FILLER_PHRASES)
        if level in (CompressionLevel.AGGRESSIVE, CompressionLevel.MAX):
            phrases.extend(self.AGGRESSIVE_FILLER_PHRASES)

        # 按长度降序排列，确保优先匹配更长的词组
        phrases.sort(key=len, reverse=True)

        # 转义正则特殊字符
        escaped = [re.escape(p) for p in phrases]

        # 构建填充词匹配正则：使用词边界(\b)确保完整单词匹配
        self._filler_pattern = re.compile(
            r'\b(' + '|'.join(escaped) + r')\b',
            re.IGNORECASE
        )

        # 用于清理匹配后多余空格和标点的模式
        self._cleanup_comma_space = re.compile(r',\s+')
        self._cleanup_leading_comma = re.compile(r'^[,\s]+')
        self._cleanup_double_spaces = re.compile(r'  +')

    def compress(self, text: str) -> CompressionResult:
        """压缩文本

        Args:
            text: 待压缩的文本

        Returns:
            压缩结果对象
        """
        if not text or not text.strip():
            return CompressionResult(
                original_text=text,
                compressed_text=text,
                original_length=len(text),
                compressed_length=len(text),
                reduction_ratio=0.0,
            )

        original_length = len(text)
        compressed = text

        # 第一步：提取并保护代码块
        code_blocks: list[str] = []
        compressed = self._extract_code_blocks(compressed, code_blocks)

        # 第二步：填充词去除
        compressed = self._remove_filler_words(compressed)

        # 第三步：重复检测（MEDIUM及以上级别启用）
        if self.level in (
            CompressionLevel.MEDIUM,
            CompressionLevel.AGGRESSIVE,
            CompressionLevel.MAX,
        ):
            compressed = self._remove_duplicates(compressed)

        # 第四步：格式压缩
        compressed = self._compress_format(compressed)

        # 第五步：恢复代码块
        compressed = self._restore_code_blocks(compressed, code_blocks)

        compressed_length = len(compressed)
        reduction = 0.0
        if original_length > 0:
            reduction = round((original_length - compressed_length) / original_length, 4)

        return CompressionResult(
            original_text=text,
            compressed_text=compressed,
            original_length=original_length,
            compressed_length=compressed_length,
            reduction_ratio=reduction,
        )

    def _extract_code_blocks(self, text: str, code_blocks: list[str]) -> str:
        """提取代码块并用占位符替换

        支持围栏代码块（```）和缩进代码块。

        Args:
            text: 输入文本
            code_blocks: 用于存储提取的代码块

        Returns:
            替换了代码块的文本
        """
        # 匹配围栏代码块 ```...```
        def _replace_fenced(match: re.Match) -> str:
            code_blocks.append(match.group(0))
            return f"\n__CODE_BLOCK_{len(code_blocks) - 1}__\n"

        text = re.sub(r'```[\s\S]*?```', _replace_fenced, text)

        # 匹配缩进代码块（4空格或tab缩进的连续行）
        def _replace_indented(match: re.Match) -> str:
            code_blocks.append(match.group(0))
            return f"\n__CODE_BLOCK_{len(code_blocks) - 1}__\n"

        text = re.sub(r'((?:^[ \t]{4,}.+$\n?)+)', _replace_indented, text, flags=re.MULTILINE)

        return text

    def _restore_code_blocks(self, text: str, code_blocks: list[str]) -> str:
        """恢复之前提取的代码块

        Args:
            text: 包含占位符的文本
            code_blocks: 之前提取的代码块列表

        Returns:
            恢复了代码块的文本
        """
        for i, block in enumerate(code_blocks):
            text = text.replace(f"__CODE_BLOCK_{i}__", block)
        return text

    def _remove_filler_words(self, text: str) -> str:
        """去除填充词

        使用正则表达式匹配并去除文本中的填充词，同时清理
        填充词去除后可能残留的多余标点和空格。

        Args:
            text: 输入文本

        Returns:
            去除了填充词的文本
        """
        # 替换填充词为空字符串
        result = self._filler_pattern.sub('', text)

        # 清理残留的逗号后跟空格的情况（如 "Basically, the" -> ", the" -> "the"）
        result = re.sub(r',\s*,', ',', result)
        result = re.sub(r'\s*,\s*', ', ', result)
        result = re.sub(r'^[,\s]+', '', result, flags=re.MULTILINE)

        # 清理多余空格
        result = self._cleanup_double_spaces.sub(' ', result)

        # 清理行首行尾空白
        lines = result.split('\n')
        cleaned_lines = [line.strip() for line in lines]
        result = '\n'.join(cleaned_lines)

        return result.strip()

    def _remove_duplicates(self, text: str) -> str:
        """检测并去除重复的句子

        对连续的句子进行相似度比较，相似度超过80%的视为重复并去除。
        支持中文和英文文本。

        Args:
            text: 输入文本

        Returns:
            去除了重复内容的文本
        """
        # 按句子分割（支持中英文标点）
        sentences = re.split(r'(?<=[.!?。！？])\s*', text)
        if len(sentences) <= 1:
            return text

        unique_sentences: list[str] = []
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            is_duplicate = False
            if unique_sentences:
                # 检查与最近几个句子的相似度
                check_range = min(len(unique_sentences), 3)
                for prev in unique_sentences[-check_range:]:
                    if self._sentence_similarity(sentence, prev) > 0.8:
                        is_duplicate = True
                        break

            if not is_duplicate:
                unique_sentences.append(sentence)

        return ' '.join(unique_sentences)

    def _sentence_similarity(self, s1: str, s2: str) -> float:
        """计算两个句子的相似度

        使用字符级别的Jaccard相似度，支持中文和英文。

        Args:
            s1: 句子1
            s2: 句子2

        Returns:
            相似度 (0-1)
        """
        # 标准化：转小写、去除标点和空白
        def normalize(s: str) -> set[str]:
            s = s.lower()
            s = re.sub(r'[^\w]', '', s)
            # 对中文按字符分割，对英文按字符分割
            return set(s)

        set1 = normalize(s1)
        set2 = normalize(s2)

        if not set1 or not set2:
            return 0.0

        intersection = set1 & set2
        union = set1 | set2

        return len(intersection) / len(union)

    def _compress_format(self, text: str) -> str:
        """压缩文本格式

        去除多余空行、多余空格、Markdown格式冗余。

        Args:
            text: 输入文本

        Returns:
            格式压缩后的文本
        """
        # 去除多余空行（保留最多1个连续空行）
        text = re.sub(r'\n{3,}', '\n\n', text)

        # 去除行尾空白
        text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)

        # 去除行首多余空白（保留缩进）
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            # 去除行首多余空格（但保留有意义的缩进）
            stripped = line.strip()
            if stripped:
                # 保留最多4个空格的缩进
                indent = len(line) - len(line.lstrip())
                indent = min(indent, 4)
                cleaned_lines.append(' ' * indent + stripped)
            else:
                cleaned_lines.append('')
        text = '\n'.join(cleaned_lines)

        # 去除Markdown中多余的加粗/斜体标记（连续重复的）
        text = re.sub(r'\*\*{3,}', '**', text)
        text = re.sub(r'\*{3,}', '*', text)
        text = re.sub(r'_{3,}', '_', text)

        # 去除连续多个相同标点
        text = re.sub(r'([.!?])\1{2,}', r'\1', text)

        # 去除列表项前多余空格
        text = re.sub(r'^[ \t]+([-*+])', r'\1', text, flags=re.MULTILINE)

        return text.strip()
