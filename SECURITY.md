# Security

## What Linux Doctor does and does not do

- It works fully offline. It never connects to the internet and sends nothing anywhere.
- It only **prints** commands. It does not run them for you. The one exception is `ldoc check`, which only reads system information (`/proc`, disk sizes, `systemctl --failed`) and changes nothing.
- It does not need root.

Always read a command before running it, especially with `sudo`. Linux Doctor marks risky commands with **DANGER** or **Careful**, but no list of rules can catch everything.

## Reporting a problem

If you find a security issue (for example advice that would weaken a system without warning, or a dangerous command that is not flagged), please open a private security advisory on GitHub (Security tab > Report a vulnerability) rather than a public issue. If that is not available, open an issue without the sensitive details and ask for a private contact.
