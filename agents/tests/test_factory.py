from agents.providers.base import LLMProvider
from agents.providers.factory import create_provider


def main():

    mock = create_provider("mock")

    assert isinstance(mock, LLMProvider)

    result = mock.generate("Test prompt")

    assert result["provider"] == "mock"
    assert result["total_tokens"] == 0
    assert "MOCK RESPONSE" in result["response"]

    print("PASSED: Mock provider generation.")

    configured = create_provider()

    assert isinstance(configured, LLMProvider)
    assert type(configured).__name__ == "GeminiProvider"

    print("PASSED: Environment-based provider selection.")

    try:
        create_provider("invalid-provider")
    except ValueError:
        print("PASSED: Invalid provider rejected.")
    else:
        raise AssertionError(
            "Invalid provider was accepted."
        )

    try:
        mock.generate(" ")
    except ValueError:
        print("PASSED: Empty prompt rejected.")
    else:
        raise AssertionError(
            "Empty prompt was accepted."
        )

    print("\nPassed: 4")
    print("Failed: 0")


if __name__ == "__main__":
    main()
