# Design decisions

Key decisions behind the allocation rules and saved policies, and why we made them.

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
- **Decision:**a dropdown on the allocation form uses the latest version of the chosen policy. The run stores the policy name, version number and rules. If no policy is chosen, the form works as before.
- **Other options:**let staff pick any older version, or replace the form completely.
- **Why:**smallest change that still allows reuse, and it doesn't clash with Adam's form changes. Storing the version means each run can be traced back to its rules.
