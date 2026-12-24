"""Play one match in Webots against the official sample team and check the result.

usage: python tests/play_match.py SIMULATOR_DIR [--webots webots] [--seconds 600] [--mp4] [--keep DIR]

SIMULATOR_DIR is a clone of https://github.com/robocup-junior/rcj-soccersim. It is
copied to a temporary folder and is not modified.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def play(simulator, webots, seconds, mp4, work):
    ignore = shutil.ignore_patterns("__pycache__")
    shutil.copytree(simulator / "worlds", work / "worlds")
    shutil.copytree(simulator / "controllers", work / "controllers", ignore=ignore)
    yellow = work / "controllers" / "rcj_soccer_team_yellow"
    shutil.rmtree(yellow)
    shutil.copytree(ROOT / "rcj_soccer_team_yellow", yellow, ignore=ignore)

    env = dict(os.environ, RCJ_SIM_AUTO_MODE="1", RCJ_SIM_MATCH_TIME=str(seconds),
               RCJ_SIM_OUTPUT_PATH=str(work / "result"), RCJ_SIM_REC_FORMATS="mp4" if mp4 else "",
               RCJ_SIM_TEAM_YELLOW_NAME="Data Force", RCJ_SIM_TEAM_BLUE_NAME="Sample team")
    command = [webots, "--batch", "--mode=fast", "--stdout", "--stderr", "--minimize"]
    if not mp4:
        command.append("--no-rendering")
    run = subprocess.run(command + [str(work / "worlds" / "soccer.wbt")], env=env, timeout=1800,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return run.stdout.decode("utf-8", "replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("simulator", type=pathlib.Path)
    parser.add_argument("--webots", default="webots")
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--mp4", action="store_true")
    parser.add_argument("--keep", type=pathlib.Path, help="new folder that keeps the log and the recording")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        work = args.keep.resolve() if args.keep else pathlib.Path(folder)
        log = play(args.simulator.resolve(), args.webots, args.seconds, args.mp4, work)
        events = [json.loads(line) for path in (work / "result").glob("*.jsonl")
                  for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    finish = [event["payload"] for event in events if event["event"] == "MATCH_FINISH"]
    if not finish:
        sys.exit(log + "\nThe match did not finish.")
    print("Data Force {score_yellow} - {score_blue} Sample team, {total_match_time} s".format(**finish[0]))
    if "Traceback" in log or "[MyRobot] Runtime error" in log:
        sys.exit(log + "\nA controller reported an error.")


if __name__ == "__main__":
    main()
