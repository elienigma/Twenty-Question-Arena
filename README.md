# Twenty Questions Arena

Duel a rival by finding the secret in 20 moves. Ask yes/no questions, use one hint after 10 moves, or make a guess. A wrong guess triggers a hit. A correct guess defeats the rival and triggers fireworks. Each accepted move spends one turn. Your account saves your round and best score.

## Play the game

1. Open the [GitHub Releases page](https://github.com/elienigma/Twenty-Question-Arena/releases). Download the Windows Setup executable or the Linux amd64 Debian package from the release assets.
2. On Windows, double-click the setup executable and follow the screens. If Windows shows “Windows protected your PC” for the unsigned installer you downloaded from this repository, click **More info**, then **Run anyway**. On Ubuntu or Debian, open the package with your software installer.
3. Open **Twenty Questions Arena** from the Start menu, desktop shortcut, or applications menu. The launcher starts the local game and opens it in your browser. Keep its window open while playing.
4. On the first launch, paste your own OpenAI API key into the masked field. Click **Test key**, then **Save and play**. Select **Skip email** if you prefer to play without password recovery. To enable recovery, enter a sender address and app password in Settings, then add an email to your Arena account.
5. Create an account, start a duel, and use **Ask**, **Guess**, and **Use hint**. These are the Arena controls. A refresh reloads the saved duel.

![First-run OpenAI key setup](docs/player-setup.png)

Your OpenAI account is billed for your key's usage. The submitted GPT-6 Luna run estimated **$0.00070 per game**. The player setup defaults to GPT-4o mini, so the estimate applies to the benchmark model and token usage. See the [live report](submission/cost_report.md) and [cost estimate](submission/estimate.md).

## Player data and troubleshooting

| Item | What to do |
| --- | --- |
| Page does not open | Read the local URL in the launcher window and open it in your browser. |
| Port already busy | The launcher selects another available loopback port. |
| Key rejected or needs changing | Open **Settings**, choose your model and key, and press **Test key** again. |
| Data on Windows | Accounts, scores, and local settings are in `%APPDATA%\TwentyQuestionsArena`. The Windows uninstaller offers to remove this data, defaulting to keep it. |
| Data on Linux | Data lives in `~/.config/twenty-questions-arena/` by default. Remove the package in your software manager. Delete that data folder separately only if you want to erase your accounts and settings. |

## Develop the game

Download or clone the source repository. Follow [DEVELOPING.md](DEVELOPING.md) for setup, tests, and installer builds. See [verification notes](docs/verification.md), [ARCHITECTURE.md](ARCHITECTURE.md) for the browser and API flow and [database setup](DATABASE_SETUP.md) for the optional PostgreSQL developer configuration.
