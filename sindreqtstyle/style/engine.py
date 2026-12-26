"""只根据模板实际用到的参数缓存 QSS，避免无界的主题组合缓存。"""

from functools import lru_cache
from pathlib import Path
from string import Template


@lru_cache(maxsize=1)
def source():
    """按文件名排序拼接 QSS；模板缺失时明确报错，而不是默默回退。"""
    files = sorted(Path(__file__).with_name("templates").glob("*.qss"))
    if not files:
        raise RuntimeError("missing packaged QSS templates")
    template = Template("\n".join(f.read_text("utf-8") for f in files))
    if not template.is_valid():
        raise ValueError("invalid packaged QSS template")
    return template, sorted(template.get_identifiers())


@lru_cache(maxsize=32)
def render(items):
    return source()[0].substitute(dict(items))


def style_sheet(tokens):
    """渲染 QSS；校验所有必需参数后再触碰现有 QApplication。"""
    return render(tuple((k, str(tokens[k])) for k in source()[1]))
