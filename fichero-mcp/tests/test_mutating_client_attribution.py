"""#4469: MCP mutations prefer the agent account and always tag their surface.

Every mutating tool routes through ``_mutating_client``: the agent session
when one is stored (actor=agent in the audit), otherwise the owner credential
— in which case the X-Fichero-Client tag keeps the audit row truthful about
which surface acted (actor=owner, client=fichero-mcp) instead of silently
impersonating the app.
"""

from unittest.mock import MagicMock, patch

from fichero_mcp import server


def _mock_client():
    client = MagicMock()
    client.__enter__ = MagicMock(return_value=client)
    client.__exit__ = MagicMock(return_value=False)
    return client


def test_mutating_client_prefers_the_agent_session():
    agent = _mock_client()
    with patch.object(server, "_agent_client", return_value=agent):
        assert server._mutating_client() is agent


def test_mutating_client_falls_back_to_owner_only_when_no_agent_session():
    owner = _mock_client()
    with (
        patch.object(
            server, "_agent_client", side_effect=RuntimeError("no session")
        ),
        patch.object(server, "_client", return_value=owner),
    ):
        assert server._mutating_client() is owner


def test_both_client_builders_tag_the_mcp_surface(isolated_mcp_env, monkeypatch):
    # A remote https base URL: this test is about the surface TAG. A client never builds over plain
    # http (#7681), and a loopback https one dials the engine for its certificate; a remote one does not.
    monkeypatch.setitem(server._CONFIG, "base_url", "https://engine.test:9")
    owner = server._client()
    try:
        assert owner.client_name == "fichero-mcp", (
            "without the tag, an owner-credential MCP mutation audits as the "
            "app — a false record (#4469)"
        )
    finally:
        owner.close()


def test_generated_mutations_route_through_mutating_client_and_reads_do_not():
    """WHY (openapi.mcp.mutations-act-as-the-agent, #5453): a generated tool that changes data
    must call as the agent account when one exists, so the audit names the agent; a read must not
    need one. Both clients are patched, and each tool must reach exactly the one it should."""
    from fichero_mcp import openapi_tools_generated as generated

    reader, writer = _mock_client(), _mock_client()
    with patch.object(server, "_client", return_value=reader), patch.object(
        server, "_mutating_client", return_value=writer
    ):
        generated.fichero_hpc_test_cluster(cluster_id="c1")
        generated.fichero_hpc_list_clusters()
    assert writer.request.call_args[0][:2] == ("POST", "/api/hpc/clusters/c1/test")
    assert reader.request.call_args[0][:2] == ("GET", "/api/hpc/clusters")
    assert writer.request.call_count == 1 and reader.request.call_count == 1
