---
status: testing
phase: 01-runnable-stack-and-accounts
source: [01-VERIFICATION.md]
started: 2026-11-27T14:27:28.248Z
updated: 2026-11-27T14:27:28.248Z
---

## Current Test

number: 1
name: Fresh-clone first impression
expected: |
  Images build, all four containers become healthy, the Sign in page renders with the logo header, Sign in and Register links, Email, Password, Keep me signed in (checked), Sign in button and Forgot password? link
awaiting: user response

## Tests

### 1. Fresh-clone first impression. In an empty directory run git clone of the repository, then docker compose up with no .env file, then open http://localhost:8080
expected: Images build, all four containers become healthy, the Sign in page renders with the logo header, Sign in and Register links, Email, Password, Keep me signed in (checked), Sign in button and Forgot password? link
result: [pending]

### 2. Compare Sign in, Register and Forgot password screens with Appendix B of .planning/reference/requirements-v4.txt
expected: Same fields, labels and buttons as the wireframes: Register has Email, Username, Password, Confirm password, Create account; Forgot password has Enter your email to reset password and Send reset link. Typing Alice in Username shows alice
result: [pending]

### 3. Mailpit click-through. Register a user, sign out, click Forgot password?, enter the email, click Open the mail inbox, open the message in Mailpit, click the link
expected: Inbox opens at /mailpit/ in the same origin with the message listed; the link opens Set a new password; the new password is accepted, the page goes to Sign in with a confirmation notice; opening the same link again says Reset link is invalid or has expired
result: [pending]

### 4. Two-browser Sessions and Change password check. Sign in as one user in browser A (Keep me signed in checked) and browser B (a different browser or a private window). In B open Change password and change it. Reload A. Open Sessions in A
expected: A stays signed in after B changed the password. Sessions lists two rows with browser and OS label, IP address, Signed in time and Expires time; the A row shows Current session. Then request a reset from a third tab and finish it: both A and B are sent to Sign in with the Your session has ended notice on next navigation
result: [pending]

### 5. Keep me signed in unchecked, D-03. In a browser without session restore (not Chrome with Continue where you left off) sign in with the box unchecked, quit the browser completely, reopen, open http://localhost:8080. Repeat with the box checked
expected: Unchecked: asked to sign in again. Checked: still signed in. The server-side cookie has no Max-Age when unchecked (verified by smoke) and Max-Age 2592000 when checked (verified), so only browser behaviour is left
result: [pending]

### 6. Check the IP shown on the Sessions screen from a real browser on the reviewer machine
expected: An address is shown. On Docker Desktop it is the VM gateway (the verifier saw 192.168.65.1 for every request), not the host LAN address; confirm that is acceptable for SESS-01 IP details
result: [pending]

## Summary

total: 6
passed: 0
issues: 0
pending: 6
skipped: 0
blocked: 0

## Gaps
