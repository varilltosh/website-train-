#!/usr/bin/env python3
"""Build index.html: a self-contained page that BUILDS copy-paste commands for setup_train. It runs nothing.

    python3 build.py                       # reads ../setup_train
    python3 build.py --repo /path/to/setup_train --url https://github.com/<you>/<repo>.git

Needs PyYAML. If your python lacks it:  ../setup_train/.venv/bin/python build.py
Re-run it whenever setup_train's configs change (new keys, new defaults), then reload the page.
"""
import argparse, datetime, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# keys the form does not show (handled by dedicated fields / by the scripts themselves)
HIDDEN = {"name", "stage", "motions.files", "training.resume_run", "training.init_checkpoint"}
HIDDEN_PREFIX = ("motions.loader.",)
# must equal the Stage-1 run's values or the checkpoint cannot be loaded (setup_train/scripts/train_exp.py checks this)
LOCKED = ["task", "observations.history_length", "observations.critic_dr_params", "observations.actor_privileged",
          "training.actor_hidden", "training.critic_hidden", "training.activation"]
MAIN = ["training.max_iterations", "training.num_envs", "training.seed", "training.save_interval", "training.learning_rate"]
CHOICES = {"training.lr_schedule": ["adaptive", "fixed"]}
STAGE_CFG = {"stage1": "configs/experiments/stage1_default.yaml", "stage2": "configs/experiments/stage2_robust.yaml"}


def comment_rows(base_yaml):
    """dotted key -> inline comment from base.yaml."""
    stack, out = [], {}
    for raw in open(base_yaml):
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        ind = len(line) - len(line.lstrip())
        m = re.match(r"\s*([A-Za-z0-9_]+):\s*(.*)$", line)
        if not m:
            continue
        key, rest = m.group(1), m.group(2)
        while stack and stack[-1][0] >= ind:
            stack.pop()
        if "  #" in rest:
            val, com = rest.split("  #", 1)
        elif "#" in rest:
            val, com = rest.split("#", 1)
        else:
            val, com = rest, ""
        out[".".join([s[1] for s in stack] + [key])] = com.strip()
        if val.strip() == "":
            stack.append((ind, key))
    return out


def flatten(d, prefix=""):
    for k, v in d.items():
        p = f"{prefix}{k}"
        if isinstance(v, dict) and v:
            yield from flatten(v, p + ".")
        else:
            yield p, v


def help_for(path, comments):
    parts = path.split(".")
    while parts:
        c = comments.get(".".join(parts))
        if c:
            return c
        parts.pop()
    return ""


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(HERE.parent / "setup_train"))
    ap.add_argument("--url", help="git URL the AWS machine clones (default: the repo's 'origin' remote)")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    if not (repo / "configs" / "base.yaml").exists():
        sys.exit(f"not a setup_train checkout: {repo}")
    sys.path.insert(0, str(repo / "tools"))
    try:
        import yaml  # noqa: F401
        import expcfg
    except ImportError as e:
        sys.exit(f"{e}. Run with a python that has PyYAML, e.g.  {repo}/.venv/bin/python {Path(__file__).name}")

    comments = comment_rows(repo / "configs" / "base.yaml")
    data = {}
    for stage, cfg_file in STAGE_CFG.items():
        cfg = expcfg.load_config(repo / cfg_file)
        fields = []
        for path, val in flatten(cfg):
            if path in HIDDEN or path.startswith(HIDDEN_PREFIX):
                continue
            h = help_for(path, comments)
            choices = CHOICES.get(path)
            if not choices:
                m = re.match(r"^([\w.\-]+(?:\s*\|\s*[\w.\-]+)+)", h)
                choices = [c.strip() for c in m.group(1).split("|")] if m else None
            fields.append(dict(path=path, default=val, help=h, choices=choices,
                               group=path.split(".")[0] if "." in path else "general", main=path in MAIN))
        fields.sort(key=lambda f: (not f["main"], MAIN.index(f["path"]) if f["main"] else 0))
        data[stage] = fields
    base = yaml.safe_load(open(repo / "configs" / "base.yaml"))
    ahead = git(repo, "rev-list", "--count", "@{u}..HEAD")
    data.update(
        locked=LOCKED,
        loader=base["motions"]["loader"],
        repo_url=a.url or git(repo, "remote", "get-url", "origin") or "<git url of setup_train>",
        commit=git(repo, "rev-parse", "--short", "HEAD") or "?",
        dirty=bool(git(repo, "status", "--porcelain", "--untracked-files=no")),
        unpushed=int(ahead) if ahead.isdigit() else None,
        built=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    tpl = (HERE / "template.html").read_text()
    marker = "/*__DATA__*/null"
    if marker not in tpl:
        sys.exit("template.html has no data marker")
    out = tpl.replace(marker, json.dumps(data).replace("</", "<\\/"))
    (HERE / "index.html").write_text(out)
    n = sum(len(data[s]) for s in STAGE_CFG)
    notes = []
    if data["dirty"]:
        notes.append("UNCOMMITTED changes in setup_train")
    if data["unpushed"]:
        notes.append(f"{data['unpushed']} commit(s) not pushed: the AWS clone will not have them")
    print(f"wrote {HERE / 'index.html'}  ({n} settings, setup_train @ {data['commit']})")
    for x in notes:
        print("  WARNING:", x)


if __name__ == "__main__":
    main()
