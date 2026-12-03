"""Finishing places."""


def assign_places(runners):
    """Places for runners already sorted fastest first.

    Runners with the same time share a place, and the next place is skipped: 1, 2, 2, 4."""
    places = []
    for i, runner in enumerate(runners):
        if i > 0 and runner["seconds"] == runners[i - 1]["seconds"]:
            places.append(places[-1])
        else:
            places.append(i + 1)
    return places
