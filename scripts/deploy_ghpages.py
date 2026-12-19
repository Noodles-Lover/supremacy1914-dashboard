# -*- coding: utf-8 -*-
"""
Supremacy 1914 — 直接部署到 gh-pages（不經 GitHub Actions）。

上線內容由 main HEAD 的模板與腳本、連同本地 games/ 數據在暫時 worktree 內
重建而成；再將其與 games/ 數據推送到 gh-pages 分支。main 保持不變。

用法：
  python deploy_ghpages.py            # 部署（需能 push 到 origin/gh-pages，依賴 Git Credential Manager）
  python deploy_ghpages.py --no-push  # 只在本機 worktree 建好並提交，不推送（測試用）
  python deploy_ghpages.py --force    # 即使無變更也重新部署（手動重部署）
"""
import os
import sys
import shutil
import tempfile
import subprocess
import argparse
import datetime

from config import ROOT, GAMES_DIR, VENV_PY

GAMES = GAMES_DIR

def build_published_html():
    """以 main HEAD 的模板與腳本、本地 games/ 數據，在暫時 worktree 內重建 HTML，回傳其內容。"""
    src = tempfile.mkdtemp(prefix="sup_publish_")
    os.rmdir(src)  # git worktree add 需要路徑不存在
    try:
        run_git("worktree", "add", "--detach", src, "HEAD")
        dst_games = os.path.join(src, "games")
        if os.path.isdir(GAMES):
            if os.path.isdir(dst_games):
                shutil.rmtree(dst_games)
            shutil.copytree(GAMES, dst_games)
        built = os.path.join(src, "supremacy1914_dashboard.html")
        if not os.path.exists(built):
            raise RuntimeError("找不到 build_dashboard.py 或模板，無法重建 HTML。")
        r = subprocess.run([VENV_PY, os.path.join(src, "scripts", "build_dashboard.py")], cwd=src,
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"重建 HTML 失敗：{r.stdout[-500:]} {r.stderr[-500:]}")
        with open(built, encoding="utf-8") as f:
            return f.read()
    finally:
        run_git("worktree", "remove", "--force", src, check=False)
        run_git("worktree", "prune", check=False)

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def _git_can_auth(git_exe):
    """該 git 是否能在（極短時間內）完成遠端認證；用於挑選可用的 git。"""
    try:
        r = subprocess.run([git_exe, "ls-remote", "--heads", "origin"],
                           cwd=ROOT, capture_output=True, text=True, timeout=20)
        return r.returncode == 0
    except Exception:
        return False


def find_git():
    """挑選一個能認證 GitHub 的 git 執行檔，避免盲信 PATH 第一順位
    （WorkBuddy 自帶的 PortableGit 其 GCM 配置常壞掉，導致 push 失敗）。
    優先順序：使用者安裝的 Git（含 manager-core）> Program Files Git > PATH git。
    """
    candidates = [
        os.path.expanduser(r"~\Git\cmd\git.exe"),
        r"C:\Program Files\Git\cmd\git.exe",
        "git",
    ]
    for c in candidates:
        exe = shutil.which(c) if c == "git" else (c if os.path.isfile(c) else None)
        if exe and _git_can_auth(exe):
            return exe
    # 都無法認證時仍回退到 PATH 的 git（至少嘗試，錯誤會在 push 時清楚報出）
    return shutil.which("git") or "git"


GIT = find_git()


def run_git(*args, check=True, cwd=ROOT):
    r = subprocess.run([GIT, *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失敗：{r.stderr.strip()}")
    return r


def deploy(no_push=False, force=False):
    published_html = build_published_html()

    run_git("worktree", "prune", check=False)

    wt = tempfile.mkdtemp(prefix="sup_deploy_")
    os.rmdir(wt)  # git worktree add 需要路徑「不存在」
    try:
        # 確保能拿到最新的 gh-pages（公開倉庫無憑證也可 fetch）
        run_git("fetch", "origin", "gh-pages", check=False)
        # worktree add -B 要求本地分支不存在，先刪除
        run_git("branch", "-D", "gh-pages", check=False)
        # -B：明確建立/重設本地 gh-pages 分支並簽出，避免 worktree 落在 detached HEAD 導致無法 push
        run_git("worktree", "add", "-B", "gh-pages", wt, "origin/gh-pages")

        with open(os.path.join(wt, "index.html"), "w", encoding="utf-8") as f:
            f.write(published_html)
        # 數據備份：整個 games/ 複製過去（含 day_*.json，作為離機備份）
        dst_games = os.path.join(wt, "games")
        if os.path.isdir(GAMES):
            if os.path.isdir(dst_games):
                shutil.rmtree(dst_games)
            shutil.copytree(GAMES, dst_games)

        run_git("add", "-A", cwd=wt)
        diff = run_git("diff", "--cached", "--quiet", cwd=wt, check=False)
        if diff.returncode == 0 and not force:
            print("[INFO] gh-pages 內容無變更，跳過推送。")
            return
        msg = f"deploy: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
        run_git("commit", "-m", msg, cwd=wt)
        if no_push:
            print(f"[DRY] 已在本機 worktree 提交（{wt}），跳過推送。")
            return
        # 用 HEAD:refs/heads/gh-pages 推送，不依賴本地分支名稱是否恰為 gh-pages
        run_git("push", "origin", "HEAD:refs/heads/gh-pages", cwd=wt)
        print(f"[OK] 已推送 gh-pages（{msg}）。")
    finally:
        # 清理 worktree（會一併移除本地 gh-pages 分支，下次從 origin 重新簽出）
        run_git("worktree", "remove", "--force", wt, check=False)
        run_git("worktree", "prune", check=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true", help="本機建好 worktree 並提交但不推送（測試用）")
    ap.add_argument("--force", action="store_true", help="即使無變更也重新部署")
    args = ap.parse_args()
    deploy(no_push=args.no_push, force=args.force)


if __name__ == "__main__":
    main()
