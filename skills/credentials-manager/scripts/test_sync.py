import contextlib
import io
import unittest
from unittest.mock import patch

import sync


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.profile = {"example": {"apple": {}, "r2": {}}}
        self.target = ("example/test", "release", self.profile, ["apple", "r2"])
        self.writes = {}
        self.names = set()
        self.output = io.StringIO()
        for ctx in (patch.object(sync, "gh", self.github),
                    patch.object(sync, "lookup", self.keychain),
                    contextlib.redirect_stdout(self.output)):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__, None, None, None)

    def keychain(self, profile, name, read=False):
        if not read:
            return True
        return b"fixture-value"

    def github(self, *args, data=b""):
        if args[0] == "api":
            if args[-1] == ".full_name":
                return "example/test"
            if args[-1] == ".name":
                return "release"
            variables = args[1].endswith("/variables")
            return "\n".join(k for k in self.names if (k in sync.VARIABLES) == variables)
        kind, action, name, *flags = args
        self.assertEqual((action, flags), ("set", ["--repo", "example/test", "--env", "release"]))
        self.assertEqual(data, b"fixture-value")
        self.names.add(name)
        self.writes[name] = kind

    def test_plan_skip_and_rotation(self):
        with patch.object(sync, "lookup", return_value=True) as lookup:
            sync.sync(*self.target)
            self.assertTrue(all(not c.kwargs.get("read") for c in lookup.call_args_list))
        self.assertFalse(self.writes)
        self.names.add("APPLE_API_KEY_ID")
        sync.sync(*self.target, apply=True)
        self.assertEqual(len(self.writes), 6)
        self.assertNotIn("APPLE_API_KEY_ID", self.writes)
        self.assertEqual({k for k, v in self.writes.items() if v == "variable"},
                         {"R2_ACCOUNT_ID", "R2_BUCKET_NAME"})
        self.writes.clear()
        sync.sync(*self.target, apply=True)
        self.assertFalse(self.writes)
        sync.sync(*self.target, apply=True, replace=["R2_SECRET_ACCESS_KEY"])
        self.assertEqual(self.writes, {"R2_SECRET_ACCESS_KEY": "secret"})
        self.assertNotIn("fixture-value", self.output.getvalue())

    def test_wrong_target_or_denied_read_aborts_before_writes(self):
        with self.assertRaises(SystemExit):
            sync.sync("other/test", *self.target[1:], apply=True)
        with self.assertRaises(SystemExit):
            sync.sync("example/renamed", *self.target[1:], apply=True)
        with self.assertRaises(SystemExit):
            sync.sync(*self.target, apply=True, replace=["CLOUDFLARE_API_TOKEN"])
        with patch.object(sync, "lookup", side_effect=[True] * 7 + [b"first", SystemExit()]):
            with self.assertRaises(SystemExit):
                sync.sync(*self.target, apply=True)
        self.assertFalse(self.writes)


class TransportTests(unittest.TestCase):
    def test_no_secret_arguments_and_no_double_encoding(self):
        import base64
        from subprocess import CompletedProcess

        source = {"prefix": "test.", "account": "example"}
        value = base64.b64encode(b"-----BEGIN PRIVATE KEY-----\nfixture\n-----END PRIVATE KEY-----")
        with patch.object(sync.subprocess, "run", side_effect=[
            CompletedProcess([], 0, value + b"\n"), CompletedProcess([], 0, b"")
        ]) as run:
            data = sync.lookup(source, "APPLE_API_KEY_P8", read=True)
            sync.gh("secret", "set", "APPLE_API_KEY_P8", data=data)
        self.assertEqual(run.call_args.kwargs["input"], value)
        for call in run.call_args_list:
            self.assertNotIn(value.decode(), str(call.args))
