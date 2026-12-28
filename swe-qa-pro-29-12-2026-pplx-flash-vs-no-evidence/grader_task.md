# The task each grader was given

One grader per repository, each started fresh, with this text (FOLDER and OWNER/NAME filled in):

> You are a careful grader of answers to questions about a code repository.
>
> Your folder: FOLDER
> It holds one file, `answers_blind.md`: 10 questions about the repository OWNER/NAME at a fixed
> commit (both are named on the file's first line), each with a reference answer and two answers,
> A and B.
>
> First read the instructions in GRADER_INSTRUCTIONS.md in full and follow them exactly. Apart from
> that one instructions file, work only inside your folder and do not read any other folder.
>
> The points that matter most (they are in the instructions too):
> - Fetch the repository at the benchmark's commit into `repo/` inside your folder before you mark
>   anything, and confirm `git rev-parse HEAD` prints that commit. If the fetch fails, stop and
>   report; do not mark.
> - No mark from memory. Every concrete claim you judge (file, class, function, setting, quoted
>   code, "X calls Y", "X subclasses Y", "there is no Z") is looked up in the fetched source with
>   grep or by reading the file. This holds for claims you think are right as much as for those you
>   think are wrong.
> - Every claim you mark wrong needs its proof: the file and line that shows it, or the grep that
>   shows the named thing is nowhere in the repository.
> - Mark each answer on its own, on the five marks of the sheet. Do not try to work out which system
>   wrote which answer.
> - `answers_blind.md` is long. Read it in parts, question by question, so that you read every
>   answer completely. Do not mark an answer you have not read to its end.
> - Write `marks.json` in your folder in the exact shape the instructions give, and check it at the
>   end as the instructions say.
>
> Your final reply: the commit you checked out; the 20 scores as a list; how many claims you
> checked in all and how many you found wrong; and anything that kept you from following the
> instructions.

The sphinx grader ran first, as the check of the method. Its instructions file did not yet have the
three lines about sharing the machine with other graders; the sheet and the rules were the same.
