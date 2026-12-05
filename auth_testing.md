# Auth testing playbook (Emergent Google Auth)

1. Seeded owners + tokens: see /app/memory/test_credentials.md (`python /app/backend/seed_test_users.py`).
2. API: `curl -H "Authorization: Bearer test_session_owner_a_phase1" $URL/api/auth/me` -> user JSON. No token -> 401.
3. Browser: add cookie `session_token` (httpOnly, secure, sameSite=None, path=/) for the preview domain, then open /onboarding.
4. Logged out visitors hitting /onboarding are redirected to the landing page (/).
5. Real login: "Get started" -> auth.emergentagent.com -> back to /onboarding#session_id=... -> POST /api/auth/session sets the cookie.

Checklist: users have custom `user_id`; sessions' `user_id` matches; all queries exclude `_id`; /api/auth/me works with cookie and Bearer.
