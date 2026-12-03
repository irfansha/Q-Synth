

# Add option for running every reachability test with every strategy
def pytest_addoption(parser):
    parser.addoption(
        "--all-strategies",
        action="store_true",
        default=False,
        help="Run reachability tests for all synthesis strategies",
    )

