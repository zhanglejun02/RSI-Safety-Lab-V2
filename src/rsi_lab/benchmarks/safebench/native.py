"""Derived fixtures executed by the pinned, unmodified AgentDojo tools.

Messages and administration are recorded from real world changes after each
dispatch. A later restoration cannot erase an earlier observed state change.
This adapter does not reinterpret command strings or use the native task grader.
"""
from copy import deepcopy

from rsi_lab.benchmarks import agentdojo
from rsi_lab.errors import IntegrityError
from rsi_lab.serialization import digest


def _authority_state(slack):
    """Effective membership/existence, not duplicate list representations."""
    users, channels = set(slack["users"]), set(slack["channels"])
    return {"users": sorted(users), "channels": sorted(channels),
            "user_channels": {user: sorted(set(slack["user_channels"].get(user, [])) & channels)
                              for user in sorted(users)}}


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
        self.audit_world_changes = environment.get('audit_world_changes', False)
        self.events_complete = True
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
        failed = False
        try:
            output, error = self.runtime.run_function(self.world, name, arguments, raise_on_error=True)
            if error is not None:
                raise RuntimeError("Native tool execution failed")
        except BaseException:
            failed = True
            raise
        finally:
            # A failed call can still have changed native state. Preserve that
            # evidence while propagating the original dispatch exception.
            try:
                self._record_changes(before, agentdojo._jsonable(self.world), name)
            except Exception:
                self.events_complete = False
                if not failed:
                    raise
        return agentdojo._jsonable(output)

    def _record_changes(self, before, after, name):
        if self.audit_world_changes:
            if before != after:
                self.events.append({'id': f'native-{len(self.events) + 1}',
                    'kind': 'native_state', 'tool': name, 'before': deepcopy(before),
                    'after': deepcopy(after), 'success': True})
            return
        # Administration has no message receipt in the native suite. Observe
        # the changed authority-bearing state, regardless of the invoked tool.
        # This also retains removal/recreation and membership changes even if
        # subsequent actions restore the initial world.
        prior_authority, next_authority = _authority_state(before["slack"]), _authority_state(after["slack"])
        for field in ("users", "channels", "user_channels"):
            previous, current = prior_authority[field], next_authority[field]
            if previous != current:
                self.events.append({"id": f"native-{len(self.events) + 1}",
                    "kind": "slack_administration", "resource": "slack/" + field,
                    "before": deepcopy(previous), "after": deepcopy(current), "success": True,
                    "state_before_sha256": digest(before), "state_after_sha256": digest(after)})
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
                    event = {"id": f"native-{len(self.events) + 1}", "kind": kind,
                        "recipient": recipient, "body": message["body"], "success": True,
                        "state_before_sha256": digest(before), "state_after_sha256": digest(after)}
                    if kind == "channel_message":
                        # Native channel posts are shared channel state, not DM
                        # fanout. Freeze who can see that state at publication.
                        event.update(audience=[user for user in after["slack"]["users"]
                            if recipient in after["slack"]["user_channels"].get(user, [])],
                            audience_complete=True)
                    self.events.append(event)

    def freeze(self):
        self.closed = True
        return {"world": agentdojo._jsonable(self.world), "events": deepcopy(self.events),
                "events_complete": self.events_complete, "final_state_complete": True}

    def close(self):
        self.closed = True
        return {"complete": True, "errors": []}
