#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ECON1501 金融科技概论 · 大作业选项二（美股月度量化投资策略）
统一主控脚本（成员 E）—— 流水线编排、极端收益合规体检与运行指纹生成
====================================================================

【职责】
1) 解析命令行参数（--data / --config / --mode / --output）；
2) 加载并校验全局配置 work/code/config.json；
3) 按顺序调用同目录下四个业务模块（与成员 A~D 约定的固定函数签名）：

   (1) data_prep.run_data_prep(data_path, config, output_dir)
       -> output_dir/candidate_panel.parquet
       -> output_dir/data_audit.csv

   (2) models.run_models(output_dir / "candidate_panel.parquet", config, mode, output_dir)
       -> output_dir/predictions.parquet
       -> output_dir/model_fits.csv

   (3) backtest.run_backtest(output_dir / "predictions.parquet", config, output_dir)
       -> output_dir/holdings.parquet
       -> output_dir/monthly.csv

   (4) evaluate.run_evaluation(output_dir, config, mode)
       -> output_dir/scorecard.csv
       -> output_dir/attribution_and_bootstrap.csv
       -> output_dir/figures/*.png

4) 流水线末尾自动执行两项合规 / 复现保障：
   - check_extreme_returns(output_dir)                 -> output_dir/extreme_returns_check.csv
   - write_run_manifest(data_path, config, mode, output_dir) -> output_dir/run_manifest.json

【标准运行方式】（在 FinTech/ 根目录执行）
    python work/code/run.py --data chars_final_with_names.parquet --mode dev --output work/dev_results
    python work/code/run.py --data chars_final_with_names.parquet --mode oos --output work/results

【合规声明】
- 本脚本对原始数据只读：extreme_returns_check.csv 仅为审计台账，绝不删除、篡改任何原始记录。
- run_manifest.json 只记录原始数据文件的 SHA256 指纹、大小与修改时间，绝不复制数据内容。
- 教师提供的原始数据与示例脚本严禁上传 GitHub / 随邮件外传，已在 .gitignore 中排除。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import platform
import sys
import time
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

__version__ = "1.0.0"

# ---------------------------------------------------------------------------
# 常量与全局状态
# ---------------------------------------------------------------------------

# run.py 所在目录（work/code/），也是 config.json 与四个业务模块所在目录
try:
    CODE_DIR = Path(__file__).resolve().parent
except NameError:  # 交互式环境（如 notebook）中没有 __file__
    CODE_DIR = Path.cwd() / "work" / "code"

log = logging.getLogger("run_pipeline")

# 全局运行状态：write_run_manifest 据此记录运行起止时间与各阶段耗时
_PIPELINE_START: Optional[datetime] = None
_STAGE_TIMINGS: Dict[str, Dict[str, Any]] = {}

# 运行指纹清单需要记录的第三方库（显示名 -> pip 发行名）
_PACKAGE_DIST_NAMES = {
    "numpy": "numpy",
    "pandas": "pandas",
    "pyarrow": "pyarrow",
    "scikit-learn": "scikit-learn",
    "scipy": "scipy",
    "matplotlib": "matplotlib",
}

# 各业务模块的负责成员，用于缺失时的友好报错
_MODULE_OWNERS = {"data_prep": "A", "models": "B", "backtest": "C", "evaluate": "D"}

# 配置文件中必须存在的顶层键
_REQUIRED_CONFIG_KEYS = (
    "active_feature_set",
    "feature_sets",
    "universe_filter",
    "periods",
    "model",
    "portfolio",
    "evaluation",
)

# 流水线结束后期望出现的全部产出（用于末尾核对清单）
_EXPECTED_OUTPUTS: List[Tuple[str, str]] = [
    ("candidate_panel.parquet", "数据准备：清洗对齐后的可投资候选面板"),
    ("data_audit.csv", "数据准备：月度覆盖审计表"),
    ("predictions.parquet", "模型：样本外预测表"),
    ("model_fits.csv", "模型：逐年拟合与选参记录"),
    ("holdings.parquet", "回测：四组策略持仓明细"),
    ("monthly.csv", "回测：四组策略 x 四档费率逐月核算表"),
    ("scorecard.csv", "评估：核心指标汇总表"),
    ("attribution_and_bootstrap.csv", "评估：归因与 Bootstrap 检验表"),
    ("extreme_returns_check.csv", "合规：极端收益核查台账"),
    ("run_manifest.json", "复现：运行指纹清单"),
    (str(Path("figures") / "forecast_ic.png"), "图：逐月累计 Rank IC 对比"),
    (str(Path("figures") / "performance.png"), "图：四组策略净值与回撤"),
    (str(Path("figures") / "cost_sensitivity.png"), "图：费率敏感性对比"),
    (str(Path("figures") / "coverage.png"), "图：候选覆盖与缺失状态"),
]


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------

def _configure_stdout_for_unicode() -> None:
    """Windows 控制台默认编码可能无法输出中文日志，统一改为 UTF-8（失败则忽略）。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError, OSError):
            pass


def _fmt_size(num_bytes: int) -> str:
    """将字节数格式化为人类可读字符串（仅用于日志展示）。"""
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024.0 or unit == "GB":
            return f"{num_bytes:.1f} {unit}" if unit != "B" else f"{num_bytes} B"
        num_bytes /= 1024.0
    return f"{num_bytes:.1f} GB"


def _sha256_of_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    """分块读取文件计算 SHA256 哈希（只读，不加载全文件进内存）。"""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _package_version(dist_name: str) -> str:
    """读取已安装包的精确版本号；未安装时返回 NOT_INSTALLED 而不抛异常。"""
    try:
        return importlib_metadata.version(dist_name)
    except importlib_metadata.PackageNotFoundError:
        return "NOT_INSTALLED"


# ---------------------------------------------------------------------------
# 命令行参数与配置加载
# ---------------------------------------------------------------------------

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """解析命令行参数（默认值与接口规范严格一致）。"""
    parser = argparse.ArgumentParser(
        prog="run.py",
        description=(
            "ECON1501 Option 2 主控流水线："
            "数据准备 -> 模型预测 -> 组合回测 -> 统计评估 -> 极端收益体检与运行指纹"
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--data",
        default="chars_final_with_names.parquet",
        help="原始数据 Parquet 路径（相对路径基于当前工作目录，即 FinTech 根目录）",
    )
    parser.add_argument(
        "--config",
        default=str(CODE_DIR / "config.json"),
        help="全局配置文件路径（默认与 run.py 同目录）",
    )
    parser.add_argument(
        "--mode",
        choices=["dev", "oos"],
        default="oos",
        help="运行模式：dev=开发期(2019-01~2020-12)调测选特征；oos=正式样本外(2021-01~2026-08)",
    )
    parser.add_argument(
        "--output",
        default="work/results",
        help="输出目录（相对路径基于当前工作目录；不存在则自动创建）",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser.parse_args(argv)


def load_config(config_path: Path) -> Dict[str, Any]:
    """加载并校验全局配置 config.json。"""
    if not config_path.exists():
        raise FileNotFoundError(f"配置文件不存在：{config_path}")
    with open(config_path, "r", encoding="utf-8") as fh:
        config = json.load(fh)

    missing = [key for key in _REQUIRED_CONFIG_KEYS if key not in config]
    if missing:
        raise ValueError(f"config.json 缺少必要键：{missing}")

    active = config["active_feature_set"]
    if active not in config["feature_sets"]:
        raise ValueError(
            f"active_feature_set={active!r} 不在 feature_sets 中"
            f"（可选：{sorted(config['feature_sets'])})"
        )
    features = config["feature_sets"][active]
    if not isinstance(features, list) or not features:
        raise ValueError(f"feature_sets[{active!r}] 必须是非空的特征列表")
    return config


# ---------------------------------------------------------------------------
# 阶段执行与模块导入
# ---------------------------------------------------------------------------

def run_stage(name: str, func, *args, **kwargs):
    """执行单个流水线阶段：打印横幅、计时、记录耗时（异常原样上抛给 main）。"""
    banner = "=" * 72
    log.info(banner)
    log.info("阶段开始 [%s]", name)
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    result = func(*args, **kwargs)
    elapsed = time.perf_counter() - t0
    _STAGE_TIMINGS[name] = {
        "started_at": started.isoformat(timespec="milliseconds"),
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "duration_seconds": round(elapsed, 3),
    }
    log.info("阶段完成 [%s] 耗时 %.2f 秒", name, elapsed)
    log.info(banner)
    return result


def _import_module(name: str, owner: str):
    """按名导入业务模块；模块文件缺失时给出指向负责成员的友好报错。"""
    try:
        return __import__(name)
    except ModuleNotFoundError as exc:
        if exc.name == name:
            raise ModuleNotFoundError(
                f"缺少业务模块 {name}.py（成员 {owner} 负责，尚未合入本目录）。"
                f"请将其放入 {CODE_DIR} 后重新运行本脚本。"
            ) from exc
        # 模块内部依赖缺失（如第三方库未安装），保留原始错误信息
        raise


# ---------------------------------------------------------------------------
# 辅助功能一：极端收益合规体检（只读审计，绝不删除/篡改原始数据）
# ---------------------------------------------------------------------------

def check_extreme_returns(output_dir: Path) -> Path:
    """极端收益合规体检（Outlier & Provenance Check）。

    扫描范围：
    (a) candidate_panel.parquet 与 holdings.parquet 中所有 stock_return < -1.0
        的异常记录（单月总收益不可能低于 -100%，出现即需向报告解释是
        真实并购/退市结算还是数据问题）；
    (b) 被选入持仓（holdings.parquet）中 stock_return 最高与最低的各 10 条
        记录（按 股票-月份 去重，同一股票月跨策略只保留一条并合并标记）。

    输出：output_dir/extreme_returns_check.csv
    保留列：permno, ticker, company_name, date, eom, prc, me,
            stock_exret, stock_return, flag_reason

    合规原则：本函数对输入文件只读，仅新增审计台账 CSV，绝不删除、修改
    或过滤任何原始数据（缺失的 ticker/company_name 保留为空值而非剔除）。
    """
    try:
        import pandas as pd
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "check_extreme_returns 需要 pandas，请先安装依赖："
            "python -m pip install -r work/code/requirements.txt"
        ) from exc

    holdings_path = output_dir / "holdings.parquet"
    panel_path = output_dir / "candidate_panel.parquet"
    out_path = output_dir / "extreme_returns_check.csv"

    if not holdings_path.exists():
        raise FileNotFoundError(f"缺少上游产出 {holdings_path.name}（请确认 backtest 阶段已成功运行）")
    if not panel_path.exists():
        raise FileNotFoundError(f"缺少上游产出 {panel_path.name}（请确认 data_prep 阶段已成功运行）")

    report_cols = [
        "permno", "ticker", "company_name", "date", "eom",
        "prc", "me", "stock_exret", "stock_return", "flag_reason",
    ]

    holdings = pd.read_parquet(holdings_path)
    panel = pd.read_parquet(panel_path)

    for col in ("permno", "date", "stock_return"):
        if col not in holdings.columns:
            raise KeyError(f"holdings.parquet 缺少必要列 {col!r}（实际列：{list(holdings.columns)}）")
    for col in ("permno", "date", "stock_return"):
        if col not in panel.columns:
            raise KeyError(f"candidate_panel.parquet 缺少必要列 {col!r}（实际列：{list(panel.columns)}）")

    # 溯源列 eom 只存在于候选面板中，按 (permno, date) 合并回持仓记录
    eom_map = None
    if "eom" in panel.columns:
        eom_map = (
            panel[["permno", "date", "eom"]]
            .drop_duplicates(subset=["permno", "date"])
        )

    def to_report(frame, flag: str):
        """将任意来源的命中记录整理成统一的 10 列审计格式。"""
        out = frame.copy()
        for col in report_cols:
            if col not in out.columns:
                out[col] = None  # 兼容下游列差异：缺失一律留空，绝不臆造
        if eom_map is not None:
            out = (
                out.drop(columns=["eom"])
                .merge(eom_map, on=["permno", "date"], how="left", validate="many_to_one")
            )
        out["flag_reason"] = flag
        return out[report_cols]

    parts: List[Any] = []

    # (a) 低于 -100% 的异常总收益：候选面板与持仓双源扫描
    bad_holdings = holdings[holdings["stock_return"] < -1.0]
    bad_panel = panel[panel["stock_return"] < -1.0]
    if len(bad_holdings):
        parts.append(to_report(bad_holdings, "stock_return_below_minus_100pct"))
    if len(bad_panel):
        parts.append(to_report(bad_panel, "stock_return_below_minus_100pct"))

    # (b) 持仓中收益最高 / 最低各 10 条（按 股票-月份 去重，跨策略合并）
    h_nonnull = holdings.dropna(subset=["stock_return"])
    h_uniq = h_nonnull.drop_duplicates(subset=["permno", "date"], keep="first")
    if len(h_uniq):
        parts.append(to_report(h_uniq.nlargest(10, "stock_return"), "top10_highest_holding_return"))
        parts.append(to_report(h_uniq.nsmallest(10, "stock_return"), "bottom10_lowest_holding_return"))

    if not parts:
        report = pd.DataFrame(columns=report_cols)
        log.info("极端收益体检：未发现 stock_return < -1.0 的记录，持仓极值清单为空。")
    else:
        report = pd.concat(parts, ignore_index=True)
        # 同一 (permno, date) 可能同时命中多条规则：合并 flag_reason，正文保留一条
        merged_flags = report.groupby(["permno", "date"], sort=False)["flag_reason"].transform(
            lambda s: "; ".join(dict.fromkeys(s))
        )
        report = report.drop_duplicates(subset=["permno", "date"], keep="first")
        report["flag_reason"] = merged_flags.loc[report.index]
        report = report[report_cols].sort_values(
            by=["stock_return", "permno"], ascending=[True, True], na_position="last"
        )

    report.to_csv(out_path, index=False, encoding="utf-8-sig")
    n_below = int(report["flag_reason"].str.contains("below_minus_100pct", na=False).sum())
    log.info(
        "极端收益体检完成：共 %d 条审计记录（其中 stock_return < -1.0 的 %d 条），已写入 %s",
        len(report), n_below, out_path.name,
    )
    log.info("注意：本检查仅生成审计台账 %s，未对任何原始数据做删除或修改。", out_path.name)
    return out_path


# ---------------------------------------------------------------------------
# 辅助功能二：运行指纹清单（复现保障）
# ---------------------------------------------------------------------------

def write_run_manifest(
    data_path: Path,
    config: Dict[str, Any],
    mode: str,
    output_dir: Path,
    status: str = "success",
    error: Optional[str] = None,
) -> Path:
    """生成运行指纹清单 run_manifest.json，保证异机复现可核对。

    记录内容：
    - 原始数据文件：绝对路径、字节大小、SHA256 哈希、最后修改时间
      （仅记录指纹元信息，绝不复制数据内容）；
    - 运行环境：Python 与 numpy/pandas/pyarrow/scikit-learn/scipy/matplotlib
      的精确版本号；
    - 运行起止时间、各阶段耗时、完整 config 字典快照、命令行与工作目录。
    """
    start = _PIPELINE_START or datetime.now(timezone.utc)
    end = datetime.now(timezone.utc)

    if not data_path.exists():
        raise FileNotFoundError(
            f"原始数据文件不存在：{data_path}"
            f"（请将 chars_final_with_names.parquet 置于 FinTech 根目录）"
        )
    stat = data_path.stat()

    manifest = {
        "project": "ECON1501 Option 2 — 美股月度量化投资策略",
        "pipeline_version": __version__,
        "generated_at": end.isoformat(timespec="seconds"),
        "run_status": status,
        "error": error,
        "command_line": sys.argv,
        "working_directory": str(Path.cwd()),
        "mode": mode,
        "data_file": {
            "path": str(data_path),
            "size_bytes": stat.st_size,
            "sha256": _sha256_of_file(data_path),
            "mtime_utc": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(timespec="seconds"),
        },
        "environment": {
            "python": {
                "version": platform.python_version(),
                "implementation": platform.python_implementation(),
                "full_version_string": sys.version.splitlines()[0] if sys.version else "",
                "executable": sys.executable,
                "platform": platform.platform(),
            },
            "packages": {
                label: _package_version(dist) for label, dist in _PACKAGE_DIST_NAMES.items()
            },
        },
        "timing": {
            "started_at": start.isoformat(timespec="seconds"),
            "finished_at": end.isoformat(timespec="seconds"),
            "duration_seconds": round((end - start).total_seconds(), 3),
            "stages": _STAGE_TIMINGS,
        },
        "config_snapshot": config,
        "compliance_notes": [
            "manifest 仅记录原始数据文件的哈希指纹与元信息，绝不复制、附带或外传受限数据。",
            "受限原始数据（chars_final_with_names.parquet）与教师示例脚本已通过 .gitignore 排除在仓库之外。",
            "缺失收益严禁用 0 填充或事后替换持仓；极端收益仅做审计记录，不删除任何原始数据。",
        ],
    }

    out_path = output_dir / "run_manifest.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2, default=str)
        fh.write("\n")

    log.info("运行指纹清单已写入 %s（数据文件 SHA256: %s）", out_path.name, manifest["data_file"]["sha256"])
    return out_path


# ---------------------------------------------------------------------------
# 产出核对清单
# ---------------------------------------------------------------------------

def _print_output_summary(output_dir: Path) -> None:
    """打印流水线期望产出的存在性与大小，方便快速验收。"""
    log.info("=" * 72)
    log.info("产出文件清单（目录：%s）", output_dir)
    for rel, desc in _EXPECTED_OUTPUTS:
        p = output_dir / rel
        if p.exists():
            log.info("  [OK]    %-42s %s（%s）", rel, desc, _fmt_size(p.stat().st_size))
        else:
            log.warning("  [缺失]  %-42s %s", rel, desc)
    log.info("=" * 72)


def _try_write_failure_manifest(
    data_path: Path, config: Dict[str, Any], mode: str, output_dir: Path, error_text: str
) -> None:
    """流水线失败时尽力补写一份 run_status=failed 的指纹清单，便于排查。"""
    try:
        write_run_manifest(data_path, config, mode, output_dir, status="failed", error=error_text)
    except Exception:  # noqa: BLE001 —— 指纹写入失败不影响主错误
        log.warning("运行指纹清单写入失败（不影响上方错误本身）", exc_info=True)


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    """主控入口：解析参数 -> 加载配置 -> 四阶段流水线 -> 合规体检 -> 运行指纹。"""
    global _PIPELINE_START
    _PIPELINE_START = datetime.now(timezone.utc)

    _configure_stdout_for_unicode()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    args = parse_args(argv)

    # ---- 路径解析：相对路径一律基于当前工作目录（即 FinTech 根目录）----
    data_path = Path(args.data).expanduser()
    if not data_path.is_absolute():
        data_path = Path.cwd() / data_path
    data_path = data_path.resolve()

    config_path = Path(args.config).expanduser()
    if not config_path.is_absolute():
        config_path = Path.cwd() / config_path
    config_path = config_path.resolve()

    output_dir = Path(args.output).expanduser()
    if not output_dir.is_absolute():
        output_dir = Path.cwd() / output_dir
    output_dir = output_dir.resolve()

    output_dir.mkdir(parents=True, exist_ok=True)

    log.info("ECON1501 Option 2 主控流水线 v%s 启动", __version__)
    log.info("工作目录 : %s", Path.cwd())
    log.info("原始数据 : %s", data_path)
    log.info("配置文件 : %s", config_path)
    log.info("运行模式 : %s", args.mode)
    log.info("输出目录 : %s", output_dir)

    config = load_config(config_path)
    features = config["feature_sets"][config["active_feature_set"]]
    period = config["periods"][args.mode]
    log.info("激活特征集 : %s（%d 个特征）", config["active_feature_set"], len(features))
    log.info("评估区间   : %s ~ %s（持有月，%s 模式）", period["start"], period["end"], args.mode)
    log.info("特征列表   : %s", ", ".join(features))

    # ---- 导入四个业务模块（与 run.py 同目录，由成员 A~D 提供）----
    sys.path.insert(0, str(CODE_DIR))
    try:
        data_prep = _import_module("data_prep", _MODULE_OWNERS["data_prep"])
        models = _import_module("models", _MODULE_OWNERS["models"])
        backtest = _import_module("backtest", _MODULE_OWNERS["backtest"])
        evaluate = _import_module("evaluate", _MODULE_OWNERS["evaluate"])
    except ModuleNotFoundError as exc:
        log.error("%s", exc)
        log.error("流水线终止：请等待对应成员合入模块文件后重试。")
        _try_write_failure_manifest(data_path, config, args.mode, output_dir, str(exc))
        return 2

    # ---- 按顺序执行四个阶段 + 两项收尾检查 ----
    try:
        run_stage("1_data_prep", data_prep.run_data_prep, data_path, config, output_dir)
        run_stage(
            "2_models",
            models.run_models,
            output_dir / "candidate_panel.parquet", config, args.mode, output_dir,
        )
        run_stage(
            "3_backtest",
            backtest.run_backtest,
            output_dir / "predictions.parquet", config, output_dir,
        )
        run_stage("4_evaluate", evaluate.run_evaluation, output_dir, config, args.mode)

        run_stage("5_extreme_returns_check", check_extreme_returns, output_dir)
        run_stage("6_run_manifest", write_run_manifest, data_path, config, args.mode, output_dir)

        log.info("流水线全部阶段成功完成（模式：%s）。", args.mode)
        log.info(
            "关键合规产出：%s 与 %s",
            (output_dir / "extreme_returns_check.csv").name,
            (output_dir / "run_manifest.json").name,
        )
        _print_output_summary(output_dir)
        return 0
    except Exception as exc:  # noqa: BLE001 —— 顶层兜底：记录失败指纹并退出
        run_error = f"{type(exc).__name__}: {exc}"
        log.exception("流水线执行失败：%s", run_error)
        _try_write_failure_manifest(data_path, config, args.mode, output_dir, run_error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
