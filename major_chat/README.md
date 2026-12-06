# major-chat

A full-screen terminal chat for **Major**, a very small language model.

```
pip install major-chat
major-chat
```

You need an account to use it. On first run it asks you to sign in or create one (username and password, no email), then opens the chat.
Chats are saved to your account, so `/resume` brings them back, including on another machine.

- Type `/` to see the commands; use the arrow keys to choose, Enter to run.
- `/model` choose the model (one today: `major-1`), `/theme` six colour themes (default `noir`), `/temp` and `/length` reply settings, `/resume` saved chats, `/new`, `/whoami`, `/logout`, `/quit`.
- Up and down scroll the conversation; `ctrl+p` and `ctrl+n` bring back earlier prompts; `ctrl+c` stops a reply.
- The window can be resized at any time.

The chat runs on a Major server. `major-chat` finds the current server link on its own; use `--api https://…` to point at a different one,
and `major-chat logout` to forget the saved sign-in. Major is a 43M-parameter model and gets facts wrong. It is an AI and can make mistakes.
