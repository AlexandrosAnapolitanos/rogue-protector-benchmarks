#!/usr/bin/env python3
"""SWE-QA-Pro through the engine: every question of the benchmark is asked
the way rogue-mini asks a question, and the answer is saved with its figures.

  python -m rp_agent.frame.swe_qa_pro_run --work ~/swe-qa-pro-<name of the run>

The benchmark (TIGER-Lab/SWE-QA-Pro-Bench) has 260 questions on 26
repositories, 10 on each, and one reference answer for every question.

For each repository:
  1. it is fetched at the benchmark's commit into --repos, once. A folder
     that is there already is used as it is and is never changed.
  2. the engine is told the folder (/api/qa/repo) and the questions are
     asked one at a time (/ask/stream): one engine holds one repository.
  3. each answer is saved with what the engine reports about it: the pieces
     of evidence, the judge's calls and cost, the writer's tokens, the time.

The judge is the engine's own, unless JEV_MODEL and JEV_TRIAGE_MODEL are set
in front of the command, as for the other benchmark runs. The writer is the
answer model of the app's Settings. This program reads no key and writes
none.

Nothing is marked here. The marking sheet is the benchmark's; for each
repository a file is written with the questions, the reference answers and
our answers side by side, to mark from.

A run that was stopped goes on where it stopped: a question whose answer is
saved is not asked again. A results folder holds one run: the same command
on it again is refused when the judge is another one.

  --only sphinx             only the repositories whose name contains the text
  --only sphinx,numba       several texts, with commas between them
"""
import argparse
import atexit
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request

from rp_agent import engine

ROWS = ("https://datasets-server.huggingface.co/rows?dataset="
        "TIGER-Lab%2FSWE-QA-Pro-Bench&config=default&split=test")
HOME = os.path.expanduser("~")
# the engine's own printed lines of this run (not in the results folder)
ENGINE_LOG = str(engine.HOME / "swe-qa-pro-engine-log.txt")
# a settings line is kept in the record only when its name is one of the
# engine's tuning names; a name of a key or an address is never kept
TUNING = re.compile(r"^(JEV|SEMBLE|QA|WRITER|SPEC)_[A-Z0-9_]+$")
NOT_KEPT = re.compile(r"KEY|SECRET|TOKEN|PASSWORD|LICENCE|URL")
KEY_LIKE = re.compile(r"sk-[A-Za-z0-9_\-]{6,}")


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def shown(value, form):
    return "not known" if value is None else form.format(value)


# ── the questions ────────────────────────────────────────────────────────────

def questions(path):
    """The benchmark's questions, in the benchmark's own order. They are
    downloaded once and saved; every later run reads the saved file, so all
    runs ask the very same questions."""
    if not os.path.exists(path):
        print(f"downloading the benchmark's questions to {path} …", flush=True)
        rows, total = [], None
        while total is None or len(rows) < total:
            req = urllib.request.Request(
                f"{ROWS}&offset={len(rows)}&length=100",
                headers={"User-Agent": "rogue-mini swe_qa_pro_run"})
            with urllib.request.urlopen(req) as res:
                page = json.loads(res.read().decode("utf-8"))
            total = page["num_rows_total"]
            if not page["rows"]:
                break
            for r in page["rows"]:
                if r.get("truncated_cells"):
                    raise SystemExit("The download cut a question or an answer "
                                     "short. Nothing was saved.")
                rows.append({k: r["row"][k] for k in
                             ("repo", "commit_id", "question", "answer",
                              "cluster", "qa_type")})
        if len(rows) != total:
            raise SystemExit(f"The download gave {len(rows)} of {total} "
                             "questions. Nothing was saved.")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    # the number of a question: its place among its repository's questions
    seen, out = {}, []
    for r in rows:
        seen[r["repo"]] = seen.get(r["repo"], 0) + 1
        out.append({**r, "n": seen[r["repo"]]})
    return out


# ── the repositories ─────────────────────────────────────────────────────────

def git(folder, *args):
    return subprocess.run(["git", "-C", folder, *args],
                          capture_output=True, text=True)


def checkout(repo, commit, repos):
    """The repository's folder, at the benchmark's commit. A folder that is
    there is only looked at: when it is at another commit the run stops and
    says so, and the folder is left as it is."""
    folder = os.path.join(repos, repo.replace("/", "__"))
    if os.path.isdir(folder):
        head = git(folder, "rev-parse", "HEAD").stdout.strip()
        if head != commit:
            raise SystemExit(
                f"{folder} is not at the benchmark's commit.\n"
                f"  it is at:  {head or 'no commit'}\n"
                f"  wanted:    {commit}\n"
                "It was left as it is. Move it away, or give another folder "
                "with --repos.")
        return folder
    # fetched beside its place and moved there when it is whole, so a fetch
    # that was stopped is never taken for a finished one
    part = folder + ".part"
    os.makedirs(part, exist_ok=True)
    print(f"  fetching {repo} at {commit[:10]} …", flush=True)
    steps = (["init", "-q"],
             ["fetch", "-q", "--depth", "1",
              f"https://github.com/{repo}.git", commit],
             ["checkout", "-q", "--detach", "FETCH_HEAD"])
    for step in steps:
        done = git(part, *step)
        if done.returncode != 0:
            raise SystemExit(f"git {' '.join(step)} failed for {repo}:\n"
                             f"{done.stderr.strip()[-600:]}")
    if git(part, "rev-parse", "HEAD").stdout.strip() != commit:
        raise SystemExit(f"{part} did not end at the commit {commit}.")
    os.rename(part, folder)
    return folder


# ── the engine ───────────────────────────────────────────────────────────────

_engine = {}


def start_engine():
    """An engine of this run's own, with the judge's names this command was
    started with. It is started as rogue-mini starts it (rp_agent.engine);
    the one difference: what the engine prints is kept in a file, because
    that is where it says when a call to the judge failed."""
    if not (engine.CODE / "codebase_qa_service.py").is_file():
        raise SystemExit(f"The engine was not found in {engine.CODE}.")
    engine.HOME.mkdir(parents=True, exist_ok=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    print("starting the evidence engine…", flush=True)
    out = open(ENGINE_LOG, "ab")
    proc = subprocess.Popen(
        [sys.executable, str(engine.CODE / "codebase_qa_service.py")],
        cwd=str(engine.HOME),
        env={**os.environ, "PORT": str(port), "PYTHONUTF8": "1",
             "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
        stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    _engine.update(proc=proc)
    atexit.register(stop_engine)
    while not engine.answers(url):
        if proc.poll() is not None:
            raise SystemExit("The evidence engine did not start (exit code "
                             f"{proc.returncode}). Its last lines are in "
                             f"{ENGINE_LOG}")
        time.sleep(0.5)
    return url


def stop_engine():
    proc = _engine.pop("proc", None)
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def log_size():
    try:
        return os.path.getsize(ENGINE_LOG)
    except OSError:
        return 0


def judge_trouble(since):
    """The lines the engine printed since `since` about a call to the judge
    that failed or was given up. Returned without anything that looks like
    a key (the engine removes keys from its lines itself; this is a second
    look)."""
    try:
        with open(ENGINE_LOG, "rb") as f:
            f.seek(since)
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [re.sub(r"user_[A-Za-z0-9]{6,}", "user_…",
                   KEY_LIKE.sub("sk-…", line.strip().lstrip("\u26a0\ufe0f ").strip()))[:300]
            for line in text.splitlines()
            if "\u26a0" in line and "Jev" in line
            and ("failed" in line or "gave up" in line)]


def ask(url, question):
    """One question, as rogue-mini asks it. Returns the answer's text, what
    the engine reported, and the error if there was one."""
    req = urllib.request.Request(
        url + "/ask/stream",
        data=json.dumps({"question": question}).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    text, problem, figures, sources = [], "", {}, []
    with urllib.request.urlopen(req) as res:
        for raw in res:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            try:
                event = json.loads(line[5:])
            except ValueError:
                continue
            kind = event.get("type")
            if kind == "answer_chunk":
                text.append(event.get("text") or "")
            elif kind == "error":
                problem = str(event.get("message"))
            elif kind == "metrics":
                figures = event.get("metrics") or {}
            elif kind == "sources":
                sources = [{k: s.get(k) for k in
                            ("file_path", "name", "score", "suggested",
                             "lifted_by")}
                           for s in event.get("sources") or []]
            elif kind == "done":
                break
    return "".join(text), figures, sources, problem


# ── the record of the run ────────────────────────────────────────────────────

def judge_names():
    return {name: os.environ.get(name, "").strip() or "the engine's own"
            for name in ("JEV_MODEL", "JEV_TRIAGE_MODEL")}


def writer_in_settings():
    """The answer model as the app's Settings name it: the model and its
    reasoning level, nothing else of the settings file."""
    s = load(str(engine.HOME / "settings.json"), {}) or {}
    custom = s.get("mode") == "custom"
    pick = lambda name: str(s.get(("answer_c_" if custom else "answer_") + name)
                            or "").strip()
    return {"mode": "custom" if custom else "openrouter",
            "model": pick("model") or "none chosen: the engine's built-in one",
            "reasoning": pick("reasoning") or "none chosen: the engine's own "
                         "(WRITER_REASONING, which is 'none' unless .env says "
                         "otherwise)"}


def tuning_lines():
    """The engine's tuning lines of rogue-protector's .env (the ones that
    differ from the built-in values are there). Names of keys and addresses
    are left out, and so is any value that looks like a key."""
    out = {}
    try:
        with open(engine.CODE / ".env", encoding="utf-8") as f:
            for line in f:
                name, eq, value = line.strip().partition("=")
                name, value = name.strip(), value.strip().strip("'\"")
                if (eq and TUNING.match(name) and not NOT_KEPT.search(name)
                        and not KEY_LIKE.search(value)):
                    out[name] = value
    except OSError:
        pass
    return out


def write_sheet(work, repo, commit, items):
    """One file for a repository: its questions, the reference answers and
    our answers, to mark from."""
    lines = [f"# {repo} at `{commit}`", ""]
    for q in items:
        got = load(os.path.join(work, repo.replace("/", "__"),
                                f"q{q['n']:02d}.json"), {}) or {}
        m = got.get("figures") or {}
        lines += [
            f"## Q{q['n']}", "", "### Question", "", q["question"], "",
            "### Reference answer", "", q["answer"], "",
            "### Our answer", "",
            got.get("answer") or f"(no answer: {got.get('error') or 'not asked yet'})",
            "",
            f"_{m.get('bodies', 'not known')} piece(s) of evidence · "
            f"{shown(m.get('total_secs'), '{:.1f}s')} · judge "
            f"{shown(m.get('jev_cost'), '${:.4f}')} · writer "
            f"{m.get('writer', 'not known')}_", ""]
    with open(os.path.join(work, repo.replace("/", "__") + ".md"), "w",
              encoding="utf-8") as f:
        f.write("\n".join(lines))


def summary(work, picked, run):
    got = [load(os.path.join(work, q["repo"].replace("/", "__"),
                             f"q{q['n']:02d}.json")) for q in picked]
    asked = [g for g in got if g]
    good = [g for g in asked if g.get("answer") and not g.get("error")]
    m = [g.get("figures") or {} for g in good]
    out = {
        "questions": len(picked), "asked": len(asked), "answered": len(good),
        "with_an_error": len(asked) - len(good),
        "judge": run["judge"], "writer_in_settings": run["writer_in_settings"],
        "writers_the_engine_reported": sorted({x.get("writer") for x in m
                                               if x.get("writer")}),
        "pieces_a_question": mean([x.get("bodies") for x in m]),
        "questions_with_0_pieces": sum(1 for x in m if not x.get("bodies")),
        "seeds_a_question": mean([x.get("seeds") for x in m]),
        "places_scored_a_question": mean([x.get("select_calls") for x in m]),
        "secs_a_question": mean([x.get("total_secs") for x in m]),
        "writer_secs_a_question": mean([x.get("writer_secs") for x in m]),
        "judge_cost": sum(x.get("jev_cost") or 0 for x in m),
        "judge_cost_a_question": mean([x.get("jev_cost") for x in m]),
        "writer_tokens_read_a_question": mean([x.get("writer_in_tokens") for x in m]),
        "writer_tokens_written_a_question": mean([x.get("writer_out_tokens") for x in m]),
        "judge_trouble_lines": sum(len(g.get("judge_trouble") or []) for g in asked),
        "questions_with_judge_trouble": sum(1 for g in asked if g.get("judge_trouble")),
    }
    save(os.path.join(work, "summary.json"), out)
    ev = (out["secs_a_question"] - out["writer_secs_a_question"]
          if out["secs_a_question"] is not None
          and out["writer_secs_a_question"] is not None else None)
    print(f"\n{out['asked']} of {out['questions']} question(s) asked: "
          f"{out['answered']} answered, {out['with_an_error']} with an error.")
    print(f"  judge:  {run['judge']['JEV_MODEL']} "
          f"(triage: {run['judge']['JEV_TRIAGE_MODEL']})")
    print("  writer: " + (", ".join(out["writers_the_engine_reported"])
                           or "not known"))
    print(f"  evidence: {shown(out['pieces_a_question'], '{:.1f}')} piece(s) a "
          f"question | questions with 0 pieces: {out['questions_with_0_pieces']}"
          f" | {shown(out['places_scored_a_question'], '{:.0f}')} place(s) "
          "scored a question")
    print(f"  time: {shown(out['secs_a_question'], '{:.1f}s')} a question "
          f"(evidence {shown(ev, '{:.1f}s')}, writer "
          f"{shown(out['writer_secs_a_question'], '{:.1f}s')})")
    print(f"  judge's cost: ${out['judge_cost']:.2f} "
          f"({shown(out['judge_cost_a_question'], '${:.4f}')} a question)")
    print(f"  the writer read "
          f"{shown(out['writer_tokens_read_a_question'], '{:,.0f}')} tokens a "
          f"question and wrote "
          f"{shown(out['writer_tokens_written_a_question'], '{:,.0f}')}")
    print(f"  calls to the judge that failed: {out['judge_trouble_lines']} "
          f"line(s) in {out['questions_with_judge_trouble']} question(s)"
          + ("" if not out["judge_trouble_lines"] else
             f"  ⚠️  see the questions' files, and {ENGINE_LOG}"))
    print(f"Saved: {work}")


# ── the run ──────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True,
                    help="the results folder of this run")
    ap.add_argument("--only", default="",
                    help="only the repositories whose name contains this "
                         "text (several: commas between them)")
    ap.add_argument("--repos", default=os.path.join(HOME, "swe-qa-pro-repos"),
                    help="where the repositories are kept")
    ap.add_argument("--questions",
                    default=os.path.join(HOME, "swe-qa-pro-questions.jsonl"),
                    help="the benchmark's questions (downloaded when the "
                         "file is not there)")
    args = ap.parse_args()
    work = os.path.abspath(os.path.expanduser(args.work))
    repos = os.path.abspath(os.path.expanduser(args.repos))
    os.makedirs(work, exist_ok=True)
    os.makedirs(repos, exist_ok=True)

    every = questions(os.path.expanduser(args.questions))
    picks = [x.strip().lower() for x in args.only.split(",") if x.strip()]
    picked = [q for q in every
              if not picks or any(x in q["repo"].lower() for x in picks)]
    if not picked:
        raise SystemExit("No repository of the benchmark has that text in "
                         "its name.")

    # One results folder, one run: the judge of the first start stays.
    run_file = os.path.join(work, "run.json")
    run = load(run_file)
    now = {"judge": judge_names(), "writer_in_settings": writer_in_settings(),
           "tuning_in_env_file": tuning_lines()}
    if run and run.get("judge") != now["judge"]:
        raise SystemExit(
            f"{work} holds a run with another judge:\n"
            f"  there: {run['judge']}\n  now:   {now['judge']}\n"
            "Give this run a results folder of its own (--work).")
    if not run:
        run = {**now, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "questions_file": os.path.expanduser(args.questions)}
        save(run_file, run)
    print(f"judge:  {now['judge']['JEV_MODEL']} "
          f"(triage: {now['judge']['JEV_TRIAGE_MODEL']})")
    print(f"writer in Settings: {now['writer_in_settings']['model']} | "
          f"reasoning: {now['writer_in_settings']['reasoning']}")

    by_repo = {}
    for q in picked:
        by_repo.setdefault(q["repo"], []).append(q)
    print(f"{len(picked)} question(s), {len(by_repo)} repository folder(s).",
          flush=True)

    url, n = None, 0
    for repo, items in by_repo.items():
        commit = items[0]["commit_id"]
        home = os.path.join(work, repo.replace("/", "__"))
        os.makedirs(home, exist_ok=True)
        todo = [q for q in items
                if not (load(os.path.join(home, f"q{q['n']:02d}.json"), {})
                        or {}).get("answer")]
        if not todo:
            n += len(items)
            print(f"{repo}: all {len(items)} answer(s) are saved already.",
                  flush=True)
            write_sheet(work, repo, commit, items)
            continue
        folder = checkout(repo, commit, repos)
        if url is None:
            url = start_engine()
        told = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{url}/api/qa/repo?folder={urllib.parse.quote(folder)}",
            data=b"", headers={"Content-Type": "application/json"},
            method="POST")).read().decode("utf-8"))
        if told.get("error"):
            raise SystemExit(f"The engine did not take {folder}: "
                             f"{told['error']}")
        for q in items:
            n += 1
            if q not in todo:
                continue
            print(f"[{n}/{len(picked)}] {repo} Q{q['n']}", flush=True)
            since, t0 = log_size(), time.time()
            try:
                answer, figures, sources, problem = ask(url, q["question"])
            except Exception as e:            # the engine went away, or the line
                answer, figures, sources = "", {}, []
                problem = f"{type(e).__name__}: {e}"
                if _engine["proc"].poll() is not None:
                    raise SystemExit(
                        "The evidence engine stopped (exit code "
                        f"{_engine['proc'].returncode}) during {repo} "
                        f"Q{q['n']}. Its last lines are in {ENGINE_LOG}. "
                        "Nothing was saved for this question; the same "
                        "command goes on from here.")
            trouble = judge_trouble(since)
            save(os.path.join(home, f"q{q['n']:02d}.json"), {
                "repo": repo, "commit": commit, "n": q["n"],
                "question": q["question"], "reference": q["answer"],
                "answer": answer, "error": problem, "figures": figures,
                "sources": sources, "judge_trouble": trouble,
                "secs_here": round(time.time() - t0, 1),
                "judge": now["judge"]})
            if problem:
                print(f"  ⚠️  no answer: {problem}", flush=True)
            else:
                print(f"  evidence: {figures.get('bodies', 'not known')} "
                      f"piece(s), {figures.get('seeds', 'not known')} seed(s), "
                      f"{figures.get('select_calls', 'not known')} place(s) "
                      f"scored | judge "
                      f"{shown(figures.get('jev_cost'), '${:.4f}')}",
                      flush=True)
                print(f"  writer: read "
                      f"{shown(figures.get('writer_in_tokens'), '{:,}')} "
                      f"tokens, wrote "
                      f"{shown(figures.get('writer_out_tokens'), '{:,}')} | "
                      f"the whole question: "
                      f"{shown(figures.get('total_secs'), '{:.1f}s')} | answer "
                      f"of {len(answer):,} characters", flush=True)
            if trouble:
                print(f"  ⚠️  {len(trouble)} line(s) about a failed call to "
                      f"the judge. First: {trouble[0]}", flush=True)
        write_sheet(work, repo, commit, items)

    summary(work, picked, run)


if __name__ == "__main__":
    main()
