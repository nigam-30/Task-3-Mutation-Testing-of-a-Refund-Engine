# Start here: Task 3, Mutation Testing of a Refund Engine

This is all you need for your certificate. `README.md` describes the full version. It is optional, for those who want to do more.

## Steps

1. **Read one rule.** A bus company gives money back when somebody cancels. Read R3 in REFUND-POLICY.md: 72 hours or more before the bus costs 10%, and so on.
2. **Find the edges.** Mistakes hide at the edges: exactly 72 hours, one minute less, exactly 24 hours. Write a table with ten test cases and the expected charge. The file worked_examples.csv helps.
3. **Measure the old tests.** In the starter folder, run python ../tools/mutate.py. It puts small mistakes into the program and looks if the tests notice. Write down the score. At the start it is about 37%.
4. **Write eight tests.** Turn eight of your cases into Python tests in a new file in starter/tests. Compare exact amounts, not only "bigger than zero".
5. **Measure again.** Run the tool again. Your score must be higher. Which small mistakes do your tests catch now?
6. **Explain it.** In 5 to 8 sentences: why can a program have mistakes although all tests are green?

## What you submit

- One public GitHub link with your table, the eight tests, both scores and your explanation

Write this title at the top of your work: **Task 3: Mutation Testing of a Refund Engine**

Paste one link that opens without signing in into Task 3 on your Torodo dashboard. More links go into the note for your reviewer.

## What your reviewer looks for

- The ten cases include the edges of the time rules.
- The eight tests check exact amounts and pass.
- The score is higher than at the start.
