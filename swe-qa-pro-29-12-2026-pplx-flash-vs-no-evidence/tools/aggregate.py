import json, os, glob, subprocess, statistics as st
names = ["correct", "complete", "relevant", "clear", "reasoning"]
rows, problems, models = [], [], {}
tot = {"x": [], "y": []}; bym = {"x": [0]*5, "y": [0]*5}
lost = {r: {"wrong_statements": 0, "missing_content": 0, "form": 0} for r in "xy"}
pres = {"x": 0, "y": 0}; wrong = {"x": 0, "y": 0}; chk = {"x": 0, "y": 0}; refc = 0; per_q = []
for kf in sorted(glob.glob("/home/claude/.gk/*__*.json")):
    k = json.load(open(kf)); name = os.path.basename(kf)[:-5]
    mf = f"/home/claude/grade/{name}/marks.json"
    if not os.path.exists(mf): problems.append(f"{name}: no marks.json"); continue
    g = json.load(open(mf))
    head = open(f"/home/claude/grade/{name}/answers_blind.md").readline()
    want = head.split("`")[1]
    got = subprocess.run(["git", "-C", f"/home/claude/grade/{name}/repo", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if got != want or g.get("commit") != want: problems.append(f"{name}: commit {got[:10]} / file says {str(g.get('commit'))[:10]} / wanted {want[:10]}")
    models[g.get("grader_model")] = models.get(g.get("grader_model"), 0) + 1
    qs = {q["n"]: q for q in g["questions"]}
    if sorted(qs) != list(range(1, 11)): problems.append(f"{name}: questions {sorted(qs)}"); continue
    rx = ry = 0
    for n in range(1, 11):
        q = qs[n]; refc += len(q.get("reference_contradicts_source") or [])
        sc = {}
        for lab in "AB":
            run = k["key"][str(n)][lab]; a = q[lab]; ms = [a[m] for m in names]
            if not all(isinstance(v, int) and 1 <= v <= 10 for v in ms): problems.append(f"{name} Q{n}{lab}: marks {ms}")
            s = sum(ms)
            if sum(a["lost"].values()) != 50 - s: problems.append(f"{name} Q{n}{lab}: lost does not add up")
            sc[run] = s; tot[run].append(s)
            for i in range(5): bym[run][i] += ms[i]
            for kk in lost[run]: lost[run][kk] += a["lost"][kk]
            pres[run] += bool(a["presentable"]); wrong[run] += len(a["wrong_claims"]); chk[run] += int(a.get("checked_claims") or 0)
        rx += sc["x"]; ry += sc["y"]; per_q.append((name, n, sc["x"], sc["y"]))
    rows.append((k["repo"], rx / 10, ry / 10))
json.dump({"rows": rows, "per_q": per_q}, open("/home/claude/.gk/_all_scores.json", "w"))
print("repositories marked:", len(rows), "| answers:", len(tot["x"]), "+", len(tot["y"]), "| grader models:", models)
print("problems:", problems or "none")
N = len(tot["x"])
print(f"\nMEAN of 50: pplx flash {sum(tot['x'])/N:.2f} ({sum(tot['x'])} of {N*50}) | no evidence {sum(tot['y'])/N:.2f} ({sum(tot['y'])} of {N*50}) | gap {(sum(tot['x'])-sum(tot['y']))/N:.2f}")
print("by mark pplx:", [round(v/N, 2) for v in bym["x"]], "| none:", [round(v/N, 2) for v in bym["y"]])
print("lost pplx:", lost["x"], "sum", sum(lost["x"].values()), "| none:", lost["y"], "sum", sum(lost["y"].values()))
print("presentable: pplx", pres["x"], "of", N, "| none", pres["y"], "of", N)
print("wrong claims: pplx", wrong["x"], "| none", wrong["y"], "| checked (graders' tallies): pplx", chk["x"], "none", chk["y"])
print("reference contradictions noted:", refc)
wins = sum(x > y for _, _, x, y in per_q); ties = sum(x == y for _, _, x, y in per_q); losses = sum(x < y for _, _, x, y in per_q)
print(f"per question: pplx higher in {wins}, equal in {ties}, lower in {losses} of {len(per_q)}")
d = [x - y for _, _, x, y in per_q]
print(f"difference per question: mean {st.mean(d):.2f}, sd {st.stdev(d):.2f}, 95% interval of the mean ±{1.96*st.stdev(d)/len(d)**0.5:.2f}")
print("answers at 40 or more: pplx", sum(v >= 40 for v in tot["x"]), "| none", sum(v >= 40 for v in tot["y"]), "| answers at 25 or less: pplx", sum(v <= 25 for v in tot["x"]), "| none", sum(v <= 25 for v in tot["y"]))
print("\nrepository                              pplx   none   gap")
for r, x, y in sorted(rows, key=lambda t: -t[1]): print(f"{r:38s} {x:5.1f}  {y:5.1f}  {x-y:5.1f}")
