# Demo access

This branch adds no username, password, seeded identity, or authentication bypass. Use a valid backend account that has a grant for the relevant workspace. The unified login form calls the existing `/auth/unified-login/` endpoint and routes to the server-selected workspace.

The demo module screens need the normal authenticated session and workspace grant; they do not sign users in. Their records are synthetic and local to that workspace grant in the current browser. A backend demo account/password was not included in the supplied frontend specification or available repository docs, so none is documented or guessed here.
