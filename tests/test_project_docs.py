"""Executable checks for the open-source delivery documentation."""

from pathlib import Path

import pytest

from corecoder.knowledge.loaders import load_sources
from corecoder.knowledge.scope import create_scope
from evals.readme_benchmark import update_readmes
from evals.report import markdown_report_path

ROOT = Path(__file__).resolve().parent.parent


def test_report_paths_follow_document_layout_and_preserve_custom_outputs(tmp_path):
    assert markdown_report_path(ROOT / "evals/results/baseline.json") == ROOT / "文档/评估报告/基础可靠性/基线评估.md"
    assert markdown_report_path(tmp_path / "custom.json") == tmp_path / "custom.md"


def test_localized_design_docs_are_indexed_without_including_resume_material(tmp_path):
    pytest.importorskip("pathspec")
    for name in ("文档/模块设计/检索说明.md", "文档/面试求职/简历.md", "项目说明.md"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# 项目说明\n检索与恢复。\n", encoding="utf-8")
    report = load_sources(create_scope(tmp_path))
    assert {doc.source_path for doc in report.documents} == {"文档/模块设计/检索说明.md", "项目说明.md"}


def test_readme_benchmark_blocks_match_checked_in_reports():
    assert update_readmes(check=True) == []


def test_delivery_docs_and_attribution_are_present():
    required = [
        "文档/模块设计/01-运行状态机.md",
        "文档/模块设计/02-工具契约与安全调度.md",
        "文档/模块设计/03-证据验证与完成判定.md",
        "文档/模块设计/04-检查点与崩溃恢复.md",
        "文档/模块设计/05-确定性对照评估.md",
        "文档/架构决策/决策-0001-保留显式主循环.md",
        "文档/架构决策/决策-0002-运行状态存入数据库.md",
        "文档/架构决策/决策-0003-使用外部证据验收.md",
        "文档/开发维护/贡献指南.md",
        "文档/开发维护/版本变更与发布说明.md",
    ]
    assert all((ROOT / path).is_file() for path in required)

    for readme_name in ("项目说明.md", "文档/使用指南/项目说明（英文）.md"):
        text = (ROOT / readme_name).read_text(encoding="utf-8")
        assert "https://github.com/he-yufeng/CoreCoder" in text
        assert "bd64cfe7ad2789fa0ab1b3a689ad160567b5cdb0" in text
        assert "Inherited" in text or "inherited work" in text
        assert "Added" in text or "personal work" in text
        assert "python -m examples.reliablecoder_demo" in text
