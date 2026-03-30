# Case Study

This project reframes agent visualization as an operator problem instead of a prompt demo.

The key design choices are:

- every step carries a policy verdict
- trust boundaries are explicit
- context artifacts are first-class objects
- incidents are linked to the original run instead of living in a separate system
- replays show how a safer policy bundle changes the path

The result is closer to runtime forensics and operational review than to a conventional LLM explainer.
