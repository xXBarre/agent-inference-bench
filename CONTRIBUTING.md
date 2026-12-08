# Contributing

Open an issue describing the problem, expected behavior and minimal reproduction. Include the server version, model configuration and platform where relevant. Use synthetic prompts; remove tokens, credentials, private URLs and sensitive data from reports.

For code changes, create a focused pull request, add or update tests, and run:

    python3 -m unittest discover -s tests -v

Changes to benchmark definitions must explain their effect on comparability. Do not fabricate benchmark results or count streaming chunks as model tokens. Contributions should comply with the MIT license. Small substantive fixes are welcome.
