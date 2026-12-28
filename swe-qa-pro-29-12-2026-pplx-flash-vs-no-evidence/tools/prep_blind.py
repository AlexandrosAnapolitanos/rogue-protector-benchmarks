"""Builds the blind sheet of one repository for a grader: per question the
reference answer and the two runs' answers as A and B, in an order drawn per
question. The footer line that names the run's figures is left out. The key
(which run is A) is saved apart from the grader's folder."""
import json, os, random, re, sys

def read(path):
    text = open(path, encoding="utf-8").read()
    head = text.split("\n", 1)[0]
    parts = re.split(r"^## Q(\d+)\n\n### Question\n\n", text, flags=re.M)
    out = {}
    for k in range(1, len(parts), 2):
        n, body = int(parts[k]), parts[k + 1]
        q, rest = body.split("\n\n### Reference answer\n\n", 1)
        ref, ans = rest.split("\n\n### Our answer\n\n", 1)
        lines = ans.rstrip("\n").split("\n")
        assert re.match(r"^_.* piece\(s\) of evidence · .*_$", lines[-1]), lines[-1][:80]
        out[n] = (q.strip(), ref.strip(), "\n".join(lines[:-1]).strip())
    return head, out

repo, sheet_x, sheet_y, grade_dir, key_dir = sys.argv[1:6]
name = repo.replace("/", "__")
head, x = read(sheet_x); head_y, y = read(sheet_y)
assert head == head_y and sorted(x) == sorted(y) == list(range(1, 11)), (head, head_y, sorted(x), sorted(y))
rng = random.Random("swe-qa-pro blind " + repo)
key, lines = {}, [head, ""]
for n in sorted(x):
    assert x[n][0] == y[n][0] and x[n][1] == y[n][1], n
    first_is_x = rng.random() < 0.5
    key[n] = {"A": "x" if first_is_x else "y", "B": "y" if first_is_x else "x"}
    a, b = (x[n][2], y[n][2]) if first_is_x else (y[n][2], x[n][2])
    lines += [f"<<<<< QUESTION {n} >>>>>", "", x[n][0], "", f"<<<<< REFERENCE ANSWER {n} >>>>>", "", x[n][1], "",
              f"<<<<< ANSWER {n}A >>>>>", "", a, "", f"<<<<< ANSWER {n}B >>>>>", "", b, "", f"<<<<< END OF QUESTION {n} >>>>>", ""]
os.makedirs(os.path.join(grade_dir, name), exist_ok=True)
open(os.path.join(grade_dir, name, "answers_blind.md"), "w", encoding="utf-8").write("\n".join(lines))
json.dump({"repo": repo, "x": sheet_x, "y": sheet_y, "key": key}, open(os.path.join(key_dir, name + ".json"), "w"), indent=1)
print(repo, "| A is x in", sum(v["A"] == "x" for v in key.values()), "of 10 |", os.path.getsize(os.path.join(grade_dir, name, "answers_blind.md")), "bytes")
