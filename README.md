# website_train_cmd: command builder for setup_train

A single page that **builds** the commands for training on the AWS machines. It runs nothing.
You fill the forms on your own computer, press 📋 Copy, and paste into the SSH terminal of the VM.
The VM itself only needs the `setup_train` repo (command line).

```bash
python3 build.py                 # reads ../setup_train  (needs PyYAML; else: ../setup_train/.venv/bin/python build.py)
xdg-open index.html              # or double-click it; no server needed
```

Tabs: **0 Prepare** (ssh, clone + setup, scp the pose file) · **1 Stage 1** (pose path on the VM, conversion options,
every config key with defaults/descriptions) · **2 Stage 2** (paste the Stage-1 checkpoint path; 🔒 settings copied from Stage 1)
· **3 Watch & results** (logs, GPU, stop, eval, package, download with scp).

* Settings are saved in the browser (localStorage). "Reset settings" goes back to the defaults.
* "keep running after logout" wraps the command in `nohup … > log &` + `tail -f log`; stop with `pkill -INT -f stage_cli.py`.
* **Rebuild after setup_train changes** (`python3 build.py`) so the form matches the code the VM clones. The page warns when it was
  built from uncommitted or unpushed setup_train commits, and shows the commit the VM should have (`git log --oneline -1`).
