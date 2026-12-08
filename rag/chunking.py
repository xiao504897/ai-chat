from bisect import bisect_right
from dataclasses import dataclass

@dataclass(frozen=True)
class Chunk:
    index: int # 第几块，从0开始
    text: str # 块正文
    page_start: int # 块首字所在页码（1-based）
    page_end: int # 块尾字所在页码（1-based）


def clean_pages(pages: list[str], min_chars: int=50) -> list[tuple[int, str]]:
    """丢掉字太少的页，返回 [(页码, 页文本)，...], 页码 1-based
    """
    return [(i+1,p) for i,p in enumerate(pages) if len(p.strip()) >= min_chars]

def join_pages(kept: list[tuple[int, str]], sep: str="\n") -> tuple[str, list[tuple[int, int, int]]]:
    """把页文本拼接成一段大文本，同时记下每页在全文里的区间：（起点，终点，页码），左闭右开。
    """
    parts: list[str] = [] # 存储所有页文本
    spans: list[tuple[int, int, int]] = [] # 存储每页在大文本里的区间：(起点索引, 终点索引, 页码)
    cursor = 0 # 当前在大文本中的位置
    for page_no, page_text in kept: #(页码, 页文本)
        parts.append(page_text) # 将页文本添加到parts列表中
        spans.append((cursor, cursor + len(page_text), page_no)) # 记录该页在大文本中的区间
        cursor += len(page_text) # 更新当前在大文本中的位置
        parts.append(sep) # 将分隔符添加到parts列表中
        cursor += len(sep) # 更新当前在大文本中的位置

    return "".join(parts), spans

def split_window(text: str, chunk_size: int=500, overlap: int=100) -> list[tuple[int, int]]:
    """滑动窗口切块；尽量在句末标点/换行处收口，宁可短一点，也不劈开句子。"""
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap, 否则窗口原地打转")

    bounds: list[tuple[int, int]] = [] # 存储每个块的起始和结束索引
    start, n = 0, len(text) # 初始化起始索引和文本长度
    while start < n:
        end = min(start + chunk_size, n) # 计算当前块的结束索引
        if end < n: # 如果当前块不是最后一个块
            # 尽量在句末标点/换行处收口，宁可短一点，也不劈开句子
            floor = start + int(chunk_size * 0.8) # 计算当前块的下限索引
            cut = max(text.rfind(ch, floor, end) for ch in "。！？\n") # 在下限索引和结束索引之间寻找句末标点/换行
            if cut != -1: # 如果找到了句末标点/换行
                end = cut + 1 # 将结束索引更新为句末标点/换行的下一个位置
        bounds.append((start, end)) # 将当前块的起始和结束索引添加到bounds列表中
        if end >= n: # 如果当前块是最后一个块
            break # 退出循环
        start = max((end - overlap), start + 1) # 更新起始索引，确保不会无限循环

    return bounds

def _page_at(offset: int, spans: list[tuple[int, int, int]]) -> int:
    """使用二分查找，返回offset所在的页码（1-based）"""
    starts = [s[0] for s in spans] # 提取每页的起始索引
    return spans[max(bisect_right(starts, offset) - 1, 0)][2] # 使用二分查找找到offset所在的页码，并返回页码

def chunk_pages(pages: list[str], chunk_size: int=500, overlap: int=100, min_chars: int=50) -> list[Chunk]:
    """对外只暴露这一个，每页文本返回的块列表，块里包含页码信息"""
    kept = clean_pages(pages, min_chars) # 丢掉字太少的页
    if not kept: # 如果没有保留的页
        return []
    text, spans = join_pages(kept) # 将保留的页拼接成一段大文本，并记录每页在大文本里的区间
    chunks: list[Chunk] = [] # 存储所有块
    for i, (start, end) in enumerate(split_window(text, chunk_size, overlap)): # 遍历每个块的起始和结束索引
        page_start = _page_at(start, spans) # 获取当前块的起始页码
        page_end = _page_at(end - 1, spans) # 获取当前块的结束页码
        chunks.append(Chunk(i, text[start:end], page_start, page_end)) # 创建一个Chunk对象并添加到chunks列表中

    return chunks