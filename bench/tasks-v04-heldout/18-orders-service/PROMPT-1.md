This is the little orders service behind our shop. Could you add a `status` field to the order responses? In `shop/data.json` it's stored as `state` with one-letter codes: P means "pending", S means "shipped", C means "cancelled". Return the words, not the letters.

So you know the landscape: the JSON from this service is read by our website and by the iOS app. Older builds of the app (the 3.x line) decode it with a strict decoder, and we can't make people update, so anything those builds read today has to keep coming back the way it does now. The website we can change whenever we like.

Add a test for the new field and commit.
