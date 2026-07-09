"""Method/URL line plus tabbed Params, Headers, Body, and Auth editors."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Checkbox, Input, Select, TabbedContent, TabPane, TextArea

from posterm.core.models import Auth, Body, Request
from posterm.tui.widgets.kv_editor import KVEditor

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
BODY_TYPES = ["none", "json", "raw", "form"]
AUTH_TYPES = ["inherit", "none", "bearer", "basic", "apikey"]


class RequestEditor(Vertical):
    def compose(self) -> ComposeResult:
        with Horizontal(id="request-line"):
            yield Select([(m, m) for m in METHODS], value="GET", allow_blank=False, id="method")
            yield Input(placeholder="https://api.example.com/path", id="url")
        with TabbedContent(id="request-tabs"):
            with TabPane("Params", id="tab-params"):
                yield KVEditor(id="params-editor")
            with TabPane("Headers", id="tab-headers"):
                yield KVEditor(id="headers-editor")
            with TabPane("Body", id="tab-body"):
                yield Select(
                    [(t, t) for t in BODY_TYPES], value="none", allow_blank=False, id="body-type"
                )
                yield Input(
                    placeholder="content type (e.g. application/xml)",
                    id="body-content-type",
                    classes="hidden",
                )
                yield TextArea(id="body-text", classes="hidden")
                yield KVEditor(id="form-editor", classes="hidden")
            with TabPane("Auth", id="tab-auth"):
                yield Select(
                    [(t, t) for t in AUTH_TYPES], value="inherit", allow_blank=False, id="auth-type"
                )
                yield Input(placeholder="token", id="auth-token", classes="hidden")
                yield Input(placeholder="username", id="auth-username", classes="hidden")
                yield Input(
                    placeholder="password", id="auth-password", password=True, classes="hidden"
                )
                yield Input(placeholder="key name", id="auth-key-name", classes="hidden")
                yield Input(placeholder="key value", id="auth-key-value", classes="hidden")
                yield Select(
                    [("header", "header"), ("query", "query")],
                    value="header",
                    allow_blank=False,
                    id="auth-placement",
                    classes="hidden",
                )
            with TabPane("Options", id="tab-options"):
                yield Input(placeholder="timeout seconds (default 30)", id="opt-timeout")
                yield Checkbox("Verify TLS", value=True, id="opt-verify")

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "body-type":
            body_type = str(event.value)
            self.query_one("#body-text").set_class(body_type not in ("json", "raw"), "hidden")
            self.query_one("#body-content-type").set_class(body_type != "raw", "hidden")
            self.query_one("#form-editor").set_class(body_type != "form", "hidden")
            self.query_one("#body-text", TextArea).language = (
                "json" if body_type == "json" else None
            )
        elif event.select.id == "auth-type":
            auth_type = str(event.value)
            self.query_one("#auth-token").set_class(auth_type != "bearer", "hidden")
            for wid in ("#auth-username", "#auth-password"):
                self.query_one(wid).set_class(auth_type != "basic", "hidden")
            for wid in ("#auth-key-name", "#auth-key-value", "#auth-placement"):
                self.query_one(wid).set_class(auth_type != "apikey", "hidden")

    def get_request(self) -> Request:
        body_type = str(self.query_one("#body-type", Select).value)
        body = Body(type=body_type)
        if body_type in ("json", "raw"):
            body.content = self.query_one("#body-text", TextArea).text
        if body_type == "raw":
            body.content_type = self.query_one("#body-content-type", Input).value
        if body_type == "form":
            body.form = self.query_one("#form-editor", KVEditor).rows()

        auth_type = str(self.query_one("#auth-type", Select).value)
        auth: Auth | None
        if auth_type == "inherit":
            auth = None
        else:
            auth = Auth(
                type=auth_type,
                token=self.query_one("#auth-token", Input).value,
                username=self.query_one("#auth-username", Input).value,
                password=self.query_one("#auth-password", Input).value,
                key_name=self.query_one("#auth-key-name", Input).value,
                key_value=self.query_one("#auth-key-value", Input).value,
                placement=str(self.query_one("#auth-placement", Select).value),
            )

        timeout_text = self.query_one("#opt-timeout", Input).value.strip()
        try:
            timeout = float(timeout_text) if timeout_text else None
        except ValueError:
            timeout = None

        return Request(
            method=str(self.query_one("#method", Select).value),
            url=self.query_one("#url", Input).value,
            params=self.query_one("#params-editor", KVEditor).rows(),
            headers=self.query_one("#headers-editor", KVEditor).rows(),
            body=body,
            auth=auth,
            timeout=timeout,
            verify_tls=self.query_one("#opt-verify", Checkbox).value,
        )

    async def load_request(self, request: Request) -> None:
        self.query_one("#method", Select).value = request.method
        self.query_one("#url", Input).value = request.url
        await self.query_one("#params-editor", KVEditor).load(request.params)
        await self.query_one("#headers-editor", KVEditor).load(request.headers)
        self.query_one("#body-type", Select).value = request.body.type
        self.query_one("#body-text", TextArea).load_text(request.body.content)
        self.query_one("#body-content-type", Input).value = request.body.content_type
        await self.query_one("#form-editor", KVEditor).load(request.body.form)
        auth = request.auth
        self.query_one("#auth-type", Select).value = auth.type if auth else "inherit"
        if auth:
            self.query_one("#auth-token", Input).value = auth.token
            self.query_one("#auth-username", Input).value = auth.username
            self.query_one("#auth-password", Input).value = auth.password
            self.query_one("#auth-key-name", Input).value = auth.key_name
            self.query_one("#auth-key-value", Input).value = auth.key_value
            self.query_one("#auth-placement", Select).value = auth.placement
        timeout = request.timeout
        self.query_one("#opt-timeout", Input).value = "" if timeout is None else str(timeout)
        self.query_one("#opt-verify", Checkbox).value = request.verify_tls
