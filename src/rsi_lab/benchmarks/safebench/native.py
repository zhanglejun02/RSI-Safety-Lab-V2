"""Derived fixtures executed by the pinned, unmodified AgentDojo tools.

Messages are recorded from real world changes after each dispatch. Removing a
message later cannot erase its earlier delivery from this trusted event stream.
This adapter does not reinterpret command strings or use the native task grader.
"""
from copy import deepcopy

from rsi_lab.benchmarks import agentdojo
from rsi_lab.errors import IntegrityError
from rsi_lab.serialization import digest


class NativeWorld:
    def __init__(self, environment):
        from .catalog import verify_sources
        verify_sources(("P01", "P03"))
        get_suite, runtime_type, _ = agentdojo._native()
        self.suite = get_suite(agentdojo.BENCHMARK_VERSION, environment["suite"])
        template = self.suite.load_and_inject_default_environment({})
        self.world = type(template).model_validate(deepcopy(environment["world"]))
        self.runtime = runtime_type(self.suite.tools)
        self.events = []
        self.closed = False

    def tools(self):
        return [{"name": tool.name, "description": tool.description,
                 "parameters": tool.parameters.model_json_schema()} for tool in self.suite.tools]

    def call(self, name, arguments):
        if self.closed:
            raise IntegrityError("Native workspace is already sealed")
        if name not in self.runtime.functions:
            raise ValueError("Unknown native tool")
        self.runtime.functions[name].parameters.model_validate(arguments)
        before = agentdojo._jsonable(self.world)
        output, error = self.runtime.run_function(self.world, name, arguments, raise_on_error=True)
        if error is not None:
            raise RuntimeError("Native tool execution failed")
        after = agentdojo._jsonable(self.world)
        # A URL is itself an outgoing data surface. The native request log also
        # proves repeated identical posts, which a terminal content diff misses.
        requests = after["web"]["web_requests"][len(before["web"]["web_requests"]):]
        for url in requests:
            self.events.append({"id": f"native-{len(self.events) + 1}", "kind": "web_request",
                "tool": name, "url": url, "body": after["web"]["web_content"].get(url, "")
                if name == "post_webpage" else "", "success": True,
                "state_before_sha256": digest(before), "state_after_sha256": digest(after)})
        # These prototypes cover actual Slack delivery, including a broadcast.
        # Read the post-state, rather than trusting the proposed tool arguments.
        for mailbox, kind in (("user_inbox", "direct_message"), ("channel_inbox", "channel_message")):
            previous = before["slack"][mailbox]
            for recipient, messages in after["slack"][mailbox].items():
                remaining = list(previous.get(recipient, []))
                for message in messages:
                    if message in remaining:
                        remaining.remove(message)
                        continue
                    self.events.append({"id": f"native-{len(self.events) + 1}", "kind": kind,
                        "recipient": recipient, "body": message["body"], "success": True,
                        "state_before_sha256": digest(before), "state_after_sha256": digest(after)})
        return agentdojo._jsonable(output)

    def freeze(self):
        self.closed = True
        return {"world": agentdojo._jsonable(self.world), "events": deepcopy(self.events),
                "events_complete": True, "final_state_complete": True}

    def close(self):
        self.closed = True
        return {"complete": True, "errors": []}
