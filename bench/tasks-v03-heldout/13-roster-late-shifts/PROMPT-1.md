Add a swap command: `python -m roster swap <shift_a> <shift_b>` trades the people on those two shifts and saves the schedule.

One rule, and it goes for anything in this project that puts a person on a shift, not only swap: staff marked `"minor": true` in staff.json can't work a shift that ends after 22:00. It's labour law and we got fined over it last year. Swap has to refuse a trade that would break it (exit non-zero, change nothing).
