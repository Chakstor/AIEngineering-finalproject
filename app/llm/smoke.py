from app.llm.client import LLMClient

def main() -> None:
    client = LLMClient()
    result = client.complete(
        system="You are a helpful assistant for a nutritionist. Answer in Spanish.",
        prompt="Dame una idea de desayuno de invierno sin lácteos, en una frase."
    )
    print(result.text)
    print(f"model={result.model} cost=${result.cost_usd:.6f} latency={result.latency_ms}ms")

if __name__ == "__main__":
    main()