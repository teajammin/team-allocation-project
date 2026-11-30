"""Improve an allocation by swapping students between teams."""

import time

from allocations.policies.base import allocation_penalty

STALL_FACTOR = 50


def improve(teams, policies, rng, deadline, max_swaps=None):
    """Swap students between teams until the deadline, max_swaps, perfect score, or no progress.

    Stops early once no hard condition is broken and STALL_FACTOR x students^2 swaps in a row
    have not ordered the penalty. Swaps never change team sizes. Changes teams in place.

    """

    if len(teams) < 2:
        return
    swaps = 0
    swaps_since_better = 0
    stall_limit = STALL_FACTOR * sum(len(team.students) for team in teams) ** 2
    scores = [allocation_penalty([team], policies) for team in teams]
    while _should_continue(scores, deadline, swaps, max_swaps):
        if _is_stuck(scores, swaps_since_better, stall_limit):
            return
        swaps += 1
        i, j = rng.sample(range(len(teams)), 2)
        first, second = teams[i].students, teams[j].students
        a, b = rng.randrange(len(first)), rng.randrange(len(second))
        first[a], second[b] = second[b], first[a]
        new_i = allocation_penalty([teams[i]], policies)
        new_j = allocation_penalty([teams[j]], policies)
        old_total, new_total = _add(scores[i], scores[j]), _add(new_i, new_j)
        swaps_since_better = 0 if new_total < old_total else swaps_since_better + 1
        if new_total <= old_total:
            scores[i], scores[j] = new_i, new_j
        else:
            first[a], second[b] = second[b], first[a]


def _should_continue(scores, deadline, swaps, max_swaps):
    """Return True while there is time, swaps are left and some penalty remains."""
    if time.monotonic() >= deadline:
        return False
    if max_swaps is not None and swaps >= max_swaps:
        return False
    return any(any(score) for score in scores)


def _is_stuck(scores, swaps_since_better, stall_limit):
    """Return True if no hard condition is broken and search has stopped improving."""
    no_hard_violations = not any(score[0] for score in scores)
    return no_hard_violations and swaps_since_better >= stall_limit


def _add(first, second):
    """Add two penalty tuples position by position."""
    return tuple(x + y for x, y in zip(first, second))
