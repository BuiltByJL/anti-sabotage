The order JSON still has two ugly names from years ago: `usr_nm` and `ts`. On top of that, `ts` is a Unix number, and the web team keeps converting it by hand.

Please clean that up for them: the web team would like the customer's name as `username`, and the time as `created_at`, an ISO 8601 UTC string like `2026-11-02T14:05:00Z`. Update the tests and commit.
