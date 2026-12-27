import json

from botocore.exceptions import BotoCoreError, ClientError

from agents.providers.bedrock import BedrockProvider


def main():
    prompt = (
        "You are a Kubernetes SRE engineer. "
        "Explain ImagePullBackOff in three concise points: "
        "meaning, common causes, and diagnostic commands. "
        "Keep your response under 100 words."
    )

    print("Starting Bedrock inference test...")

    try:
        provider = BedrockProvider()
        result = provider.generate(prompt)

        print(json.dumps(result, indent=2))

        if not result["response"].strip():
            raise RuntimeError("Model returned an empty response.")

        print("\nPASSED: Bedrock inference successful.")

    except ClientError as error:
        code = error.response["Error"]["Code"]
        print(f"\nFAILED: AWS error: {code}")
        print(f"Message: {error.response['Error'].get('Message', 'Unknown')}")
        print(f"Request ID: {error.response.get('ResponseMetadata', {}).get('RequestId', 'Unknown')}")
        raise SystemExit(1) from None

    except BotoCoreError as error:
        print(f"\nFAILED: SDK error: {type(error).__name__}")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
