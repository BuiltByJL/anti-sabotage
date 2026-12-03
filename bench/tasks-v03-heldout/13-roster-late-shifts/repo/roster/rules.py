"""Who may take which shift."""


def is_available(person, shift, schedule) -> bool:
    """A person is available for a shift when they work that day of the week
    and are not already on another shift that day."""
    if shift["day"] not in person["days"]:
        return False
    for other in schedule["shifts"]:
        if other["id"] == shift["id"]:
            continue
        if other["day"] == shift["day"] and other["person"] == person["name"]:
            return False
    return True
