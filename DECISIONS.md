# Design decisions

Key decisions behind the allocation rules and saved policies, and why we made them.


## Cohort import

### Two files matched by email
- **Decision:** students are matched between the registrations and marks files by email, ignoring spaces and capitals. If any row in a file is invalid, the upload is rejected and every error is listed by row.
- **Other options:** match on name, or skip bad rows.
- **Why:** email is unique, and the brief says never silently drop students.

### Missing or extra marks
- **Decision:** registered students with no marks are imported without a c-score and listed in a warning. Marks with no registration are left out and also listed.
- **Other options:** reject the whole upload.
- **Why:** the cohort can still be allocated with the other rules. The attainment rule stays blocked until every student has a score.

### Undisclosed values
- **Decision:** 0 or blank means not provided and is left out of every rule. Labels like "2: Man" are read as the code 2.
- **Other options:** only accept plain codes, or treat blank as its own group.
- **Why:** the sample files use labels, and students can choose not to disclose.

### Extra columns
- **Decision:** any extra column is kept as a student attribute.
- **Other options:** reject files with unknown columns.
- **Why:** the brief says these files must be accepted, and the same attribute rule uses them.

## Allocation rules

### Gender
- **Decision:** a team only fails if it has exactly 1 woman or exactly 1 man. Non-binary, unknown and blank are left out and not flagged. 
- **Other options:** flag any lone gender, including non-binary, or require an equal split.
- **Why:** Flagging a lone non-binary student could single them out, and unknown means the student didn't disclose.

### Unavoidable violations
- **Decision:** if a student is the only one of their gender or ethnicity in the whole cohort, the violation is marked unavoidable.
- **Other options:** treat it as a normal failure.
- **Why:**no allocation could ever fix it. Without this, a hard rule would make the whole run fail for something nobody can change. 

### Ethnicity
- **Decision:** a team fails if someone is the only member of their ethnic group in that team. Codes 1 to 5 count. Code 0 (unknown) and blank are ignored.
- **Other options:**require a minimum number of groups per team, or balance across the cohort.
- **Why:**it matches the gender rule, so it's easy to explain. Not isolating someone is the main concern.

### Prior attainment spread
- **Decision:**the maximum spread (highest c-score minus lowest in a team) is 15. Missing c-scores are skipped.
- **Other options:**20 (the old form default) or 10.
- **Why:**agreed at the team meeting. 20 allowed very uneven teams, and 10 was often impossible with real data. Severity is how far over 15 a team is.

### Priorities
- **Decision:**hard rules first, then soft rules by priority: gender goes before attainment. A rule with no priority goes last.
- **Other options:** add up all violations into one score.
- **Why:** confirmed at the team meeting. Using strict order means a small attainment gain can never outweigh a gender problem.

### Same attribute
- **Decision:**checks that a team shares the same value in one chosen column, such as schedule. Blanks are ignored. Severity is the number of different values minus 1.
- **Other options:**ignore blank values or count them as their own value.
- **Why:**a blank means not disclosed, so it shouldn't count as a mismatch.


## Allocation

### What makes an allocation valid
- **Decision:** every student is in exactly one team and every hard rule is met. Soft rules can be broken but are reported.
- **Other options:** accept an allocation with small hard-rule breaks.
- **Why:** this is what the brief defines as valid.

### Team sizes
- **Decision:** use as few teams as possible, with sizes differing by at most one. Team size is always a hard rule.
- **Other options:** allow uneven sizes, or make team size optional.
- **Why:** every student always gets a team and the sizes are predictable. If the limits can't be met, the run is saved as infeasible.

### Starting allocation and swap search
- **Decision:** students are sorted by c-score (missing scores last) and split into teams. A swap search then swaps students between teams, keeps swaps that make things better and undoes ones that don't. Only the two teams involved are re-checked.
- **Other options:** use a constraint solver library.
- **Why:** it's fast enough for 300 students, and the rules stay independent of any solver.

### Time limit
- **Decision:** the search stops after 20 seconds, or earlier if it stops improving.
- **Other options:** no limit, or the full 30 seconds.
- **Why:** PythonAnywhere has one worker and a 30 second limit, so 20 leaves room for saving and loading the page.

### Timed out vs infeasible
- **Decision:** "infeasible" is only used when the team sizes can't work for the cohort. "Timed out" means no allocation meeting every hard rule was found in time.
- **Other options:** report every failure as infeasible.
- **Why:** running out of time doesn't prove that no allocation exists, and the brief says not to present it that way.


## Saved policies

### Versions cannot be edited
- **Decision:**each save makes a new version. Old versions can never be changed.
- **Other options:**edit the policy in place.
- **Why:**you can always see exactly which rules a run used, and compare versions.

### Who can edit
- **Decision:**only the owner can edit. Shared policies are view-only for other staff, and students can't see policies at all.
- **Other options:**anyone who can see a policy can edit it.
- **Why:**stops someone else changing your rules without you knowing. Others can still use and view shared policies.

### No empty versions
- **Decision:**saving without changing any rules doesn't create a new version. Renaming or sharing still saves.
- **Other options:**always create a version.
- **Why:**keeps the history clean, so every version shows a real change.

### Running an allocation with a saved policy
- **Decision:** a dropdown on the allocation form uses the latest version of the chosen policy. If no policy is chosen, the form works as before. See Run history for what each run stores.
- **Other options:**let staff pick any older version, or replace the form completely.
- **Why:**smallest change that still allows reuse, and it doesn't clash with Adam's form changes. Storing the version means each run can be traced back to its rules.

## Run history

### Runs keep their own copy
- **Decision:** every run saves its own copy of the rules and of the whole cohort, including runs that failed.
- **Other options:** only store a link to the saved policy and read the students from the project.
- **Why:** old runs stay explainable after the cohort is replaced or a saved policy changes, which the brief asks for.

### Link to the saved version
- **Decision:** a run also links to the saved policy version it used. Deleting the policy keeps the run, its rules and its label, and the run page says the policy was deleted.
- **Other options:** delete runs with their policy, or don't link at all.
- **Why:** you can trace a run back to its policy, but history never disappears.

### Converting old runs
- **Decision:** migrations 0006 and 0007 convert runs saved in the old format and link them to their saved version where it still exists.
- **Other options:** delete old runs or leave them in the old format.
- **Why:** runs made before this change still display correctly.
