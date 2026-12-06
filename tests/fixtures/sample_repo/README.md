# Sample Shop

A small shop API used as a fixture for repoask tests.

## Running

Start the server with `make dev`. The API listens on port 8080.

## Architecture

Orders are created by the checkout service and paid through the billing module.
