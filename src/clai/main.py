import os
import sys
import subprocess
import argparse
import re
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

USE_SHELL = sys.platform == "win32"

def check_prerequisites(cloud):
    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY environment variable is not set.")
        sys.exit(1)
    
    cli_map = {
        "az": {"cmd": "az", "check_args": ["account", "show"], "login_cmd": ["az", "login"]},
        "aws": {"cmd": "aws", "check_args": ["sts", "get-caller-identity"], "login_cmd": ["aws", "sso", "login"]},
        "gcp": {"cmd": "gcloud", "check_args": ["auth", "list", "--filter=status:ACTIVE", "--format=json"], "login_cmd": ["gcloud", "auth", "login"]}
    }
    
    config = cli_map.get(cloud)
    if not config:
        print(f"Error: Unsupported cloud provider '{cloud}'. Supported: az, aws, gcp.")
        sys.exit(1)

    try:
        # Check if CLI is installed
        subprocess.run([config["cmd"], "--version"], capture_output=True, text=True, check=True, shell=USE_SHELL)
        
        # Check if user is logged in
        result = subprocess.run([config["cmd"]] + config["check_args"], 
                                capture_output=True, text=True, check=False, shell=USE_SHELL)
        
        if result.returncode != 0:
            print(f"Notice: You are not logged in to {cloud} ({config['cmd']}). Attempting to login...")
            login_result = subprocess.run(config["login_cmd"], shell=USE_SHELL)
            if login_result.returncode != 0:
                print(f"Error: {cloud} login failed.")
                sys.exit(1)
            
    except (FileNotFoundError, subprocess.CalledProcessError):
        print(f"Error: {cloud} CLI ('{config['cmd']}') is not installed or not in PATH.")
        sys.exit(1)

def translate_prose(cloud, prompt, debug=False):
    client = OpenAI()
    
    provider_names = {
        "az": "Azure CLI",
        "aws": "AWS CLI",
        "gcp": "Google Cloud CLI (gcloud)"
    }
    
    cli_name = provider_names.get(cloud, cloud)
    
    system_prompt = (
        f"You are an expert in {cli_name}. Your task is to translate natural language user intent into exactly one executable command. "
        "The response must contain ONLY the raw command text, with no explanations, no markdown formatting, and no backticks. "
        "\n\nIf the user's intent is missing specific details required for the command (like a resource name, region, or SKU), "
        "insert a placeholder in the format [[PARAMETER_NAME: Brief Description]]. "
        f"Example for {cloud}: [[COMMAND_TEMPLATE]]"
        "\n\nIf the intent is completely unclear or impossible to translate, provide an error message starting with '# ERROR: '."
    )
    
    # Simple templates for few-shot guidance
    if cloud == "az":
        system_prompt = system_prompt.replace("[[COMMAND_TEMPLATE]]", "az group create --name [[NAME: Resource Group Name]] --location [[LOCATION: Azure Region]]")
    elif cloud == "aws":
        system_prompt = system_prompt.replace("[[COMMAND_TEMPLATE]]", "aws s3 mb s3://[[BUCKET_NAME: Unique Bucket Name]] --region [[REGION: AWS Region]]")
    elif cloud == "gcp":
        system_prompt = system_prompt.replace("[[COMMAND_TEMPLATE]]", "gcloud storage buckets create gs://[[BUCKET_NAME: Bucket Name]] --location=[[LOCATION: GCP Region]]")
    
    try:
        response = client.chat.completions.create(
            model="gpt-5-mini", 
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
        )
        
        command = response.choices[0].message.content.strip()
        
        if debug:
            print(f"\n[DEBUG] Raw LLM Response: {command}")
            print(f"[DEBUG] Finish Reason: {response.choices[0].finish_reason}\n")
            
        return command
    except Exception as e:
        print(f"Error communicating with OpenAI: {e}")
        sys.exit(1)

def resolve_placeholders(command):
    """Find and interactively resolve placeholders in the format [[PARAM: Desc]]."""
    placeholders = re.findall(r"\[\[(.*?): (.*?)\]\]", command)
    
    if not placeholders:
        return command
    
    print("\nSome details are missing. Please provide the following information:")
    resolved_command = command
    
    for param_name, description in placeholders:
        user_input = input(f"{description} ({param_name}): ").strip()
        if not user_input:
            print(f"Error: {param_name} is required.")
            sys.exit(1)
        
        # Replace the exactly matched placeholder
        pattern = f"[[{param_name}: {description}]]"
        resolved_command = resolved_command.replace(pattern, user_input)
        
    return resolved_command

def execute_command(command):
    """Execute the command using subprocess and stream output."""
    print(f"\nExecuting: {command}\n")
    try:
        process = subprocess.Popen(command, shell=USE_SHELL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        # Stream stdout
        for line in process.stdout:
            print(line, end="")
            
        # Stream stderr
        for line in process.stderr:
            print(line, file=sys.stderr, end="")
            
        process.wait()
        
        if process.returncode != 0:
            print(f"\nCommand failed with exit code {process.returncode}")
            
    except Exception as e:
        print(f"Error executing command: {e}")

def main():
    parser = argparse.ArgumentParser(description="Natural Language Interface for Cloud CLIs (AWS, Azure, GCP)")
    parser.add_argument("cloud", choices=["az", "aws", "gcp"], help="Target cloud provider")
    parser.add_argument("intent", help="Your natural language query for the cloud")
    parser.add_argument("--debug", action="store_true", help="Show raw LLM responses and debug info")
    
    args = parser.parse_args()
    
    check_prerequisites(args.cloud)
    
    generated_command = translate_prose(args.cloud, args.intent, args.debug)
    
    if generated_command.startswith("# ERROR"):
        print(f"Failed to generate command: {generated_command}")
        sys.exit(1)
    
    # Handle missing parameters
    final_command = resolve_placeholders(generated_command)
    
    print(f"\nGenerated {args.cloud.upper()} Command:\n> {final_command}")
    
    confirm = input("\nDo you want to execute this command? (y/N): ").lower()
    if confirm == 'y':
        execute_command(final_command)
    else:
        print("Execution cancelled.")

if __name__ == "__main__":
    main()

