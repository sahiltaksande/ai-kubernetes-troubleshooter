import json

from agents.providers.gemini import GeminiProvider
from agents.providers.base import LLMProvider


def main():

    print("Starting Gemini provider integration test...")

    provider = GeminiProvider()

    assert isinstance(provider, LLMProvider)

    prompt = (
        "You are a Kubernetes SRE engineer. "
        "Explain CrashLoopBackOff, its common causes, "
        "and diagnostic commands in under 100 words."
    )

    result = provider.generate(prompt)

    print(json.dumps(result, indent=2))

    assert result["provider"] == "gemini"
    assert result["response"].strip()
    assert result["input_tokens"] > 0
    assert result["output_tokens"] > 0
    assert result["total_tokens"] > 0
    assert result["latency_ms"] > 0

    print("\nPASSED: Gemini provider integration successful.")


if __name__ == "__main__":
    main()
