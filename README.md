# clai (Cloud AI)

`clai` is a natural language interface for major Cloud CLIs (AWS, Azure, and GCP). It uses OpenAI's GPT models to translate your plain English intent into executable commands for your favorite cloud provider.

## Features

- **Multi-Cloud Support**: Supports `clai az`, `clai aws`, and `clai gcp`.
- **Natural Language Translation**: "Create a resource group in East US" -> `az group create --name rg-name --location eastus`.
- **Automatic Login**: If you're not logged in, the tool will attempt to trigger the provider's login flow.
- **Interactive Parameter Collection**: If a command requires details you didn't provide (like a specific name or location), the tool will prompt you for them.
- **Confirmation Step**: Always reviews the generated command before execution.
- **Debug Mode**: Use `--debug` to see the raw LLM output.

### Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant CLI as clai (main.py)
    participant AI as OpenAI API
    participant Cloud as Cloud CLI (az/aws/gcp)

    User->>CLI: clai [cloud] "[intent]"
    
    note over CLI: check_prerequisites()
    CLI->>Cloud: Check installation & login
    Cloud-->>CLI: Status OK
    
    note over CLI: translate_prose()
    CLI->>AI: Send prompt with intent
    AI-->>CLI: Return generated command
    
    note over CLI: resolve_placeholders()
    alt Has [[PLACEHOLDERS]]
        CLI->>User: Request missing parameter
        User-->>CLI: Provide value
    end
    
    CLI->>User: Show final command & ask confirmation
    
    User->>CLI: "y" (confirm)
    
    note over CLI: execute_command()
    CLI->>Cloud: Run command via subprocess
    Cloud-->>User: Stream output to terminal
```

## Installation

### Prerequisites

1. **Cloud CLIs**: Must have `az`, `aws`, or `gcloud` installed depending on which cloud you use.
2. **Python 3.11+**: Ensure you have Python installed.
3. **OpenAI API Key**: Required for translation. 

### Setup

1. Clone the repository:
   ```bash
   git clone <repo-url>
   cd clai
   ```

2. Install the package in editable mode:
   ```bash
   pip install -e .
   ```

3. Configure your API key:
   Create a `.env` file in the root directory or set the environment variable:
   ```bash
   OPENAI_API_KEY=your_api_key_here
   ```

## Usage

Run `clai` followed by the cloud provider (`az`, `aws`, `gcp`) and your intent:

```bash
clai az "create a storage account in West Europe"
clai aws "list all my s3 buckets"
clai gcp "list my active projects"
```

If details are missing, the tool will ask:
```
Some details are missing. Please provide the following information:
Storage Account Name (NAME): myuniqueaccount
Resource Group Name (RG): my-resources
```