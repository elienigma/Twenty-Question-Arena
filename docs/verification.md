# Verification and release checklist

## Verified

- The project owner verified the PostgreSQL source version on Windows. An active duel resumed with its previous move count and history after a browser refresh and after restarting the Arena server.
- The updated source passed 15 tests. Tests include SQLite round recovery across application restarts, BYOK validation using a simulated provider, and password reset using a test email sender.
- The PostgreSQL API accepted an account and persisted a move. Reapplying its schema left the account intact.
- The Nuxt build generated a static page. Chromium opened its first-run dialog and confirmed Save and play was disabled before testing a key.
- The Nuxt development proxy accepted same-origin registration and session requests and refused a foreign POST origin.
- A Linux Debian package was built in the development environment. Launching the extracted binary served Nuxt assets and started embedded SQLite. The tagged workflow builds its release Linux artifact on Ubuntu 22.04.
- The cost report and CSV contain 20 live GPT-6 Luna games and 380 calls. The estimate uses the same run.

## Before the final hand-in

1. Upload the project source to one GitHub repository. Check that the README's Releases and clone URLs match your actual repository.
2. Trigger the GitHub Actions workflow manually and download both artifacts. Verify the Windows build and test both packages on clean Windows and Ubuntu machines.
3. Check first launch with a wrong OpenAI key and with your own working key, then test a win, a loss, and resuming after closing and reopening the launcher.
4. Test Skip email and, if you enable SMTP, live email receipt and reset. Automated checks used a simulated provider and sender.
5. Tag the tested commit, verify both release downloads, and submit the repository URL. If your repository is private, invite your lecturer as a collaborator.

The Arena uses Ask, Guess and Hint controls in place of a walking map. On Linux the system package manager keeps personal data on uninstall; the README describes how to remove it separately.
