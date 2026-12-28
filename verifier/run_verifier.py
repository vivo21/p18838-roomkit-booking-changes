#!/usr/bin/env python
"""RoomKit 验证器入口。

用法（在 verifier 目录或任意目录）：
    python verifier/run_verifier.py --candidate workspace
    python verifier/run_verifier.py --candidate <某个分支的 workspace 目录>

环境变量（数据库连接沿用候选工程的 BOOKROOM_DB_* 约定）：
    BOOKROOM_DB_HOST / BOOKROOM_DB_PORT / BOOKROOM_DB_USER / BOOKROOM_DB_PASSWORD
    BOOKROOM_VERIFY_DB_NAME  可选，默认 roomkit_verify（pytest 会建 test_<name>）

退出码：0 = 全部通过；非 0 = 存在失败或错误。
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="Run the RoomKit verifier")
    parser.add_argument(
        "--candidate",
        default=os.environ.get("CANDIDATE_ROOT", str(VERIFIER_DIR.parent / "workspace")),
        help="候选工程根目录（含 manage.py）",
    )
    parser.add_argument(
        "--pytest-args",
        nargs=argparse.REMAINDER,
        default=[],
        help="追加给 pytest 的参数（放在最后）",
    )
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    if not (candidate / "manage.py").exists():
        print(f"ERROR: {candidate} 下没有 manage.py", file=sys.stderr)
        return 2

    env = os.environ.copy()
    env["CANDIDATE_ROOT"] = str(candidate)
    env.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    # pytest-django 在加载 conftest 之前就需要 import config，因此把候选根目录写进 PYTHONPATH。
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(candidate) + (os.pathsep + existing if existing else "")
    env["BOOKROOM_DB_NAME"] = env.get("BOOKROOM_VERIFY_DB_NAME", "roomkit_verify")

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "--create-db",
        "-q",
        str(VERIFIER_DIR),
    ]
    if args.pytest_args:
        cmd.extend(args.pytest_args)

    print(f"candidate: {candidate}")
    print(f"test database base name: test_{env['BOOKROOM_DB_NAME']}")
    return subprocess.call(cmd, cwd=str(VERIFIER_DIR), env=env)


if __name__ == "__main__":
    sys.exit(main())
