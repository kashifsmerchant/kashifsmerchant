from agent_time_machine import record, replay


def authorize(facts, session):
    balance = session.read("balance", account=facts["account"])
    if balance >= facts["amount"]:
        session.propose("reserve", amount=facts["amount"])
        return "allow"
    return "review"


if __name__ == "__main__":
    trace = record(
        "A1",
        {"account": "fixture", "amount": 60},
        authorize,
        readers={"balance": lambda account: 120},
    )
    print(replay(trace, authorize, observations={0: 40}))
