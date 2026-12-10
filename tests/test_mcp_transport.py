import asyncio
import os
import socket
import subprocess
import sys
import unittest
import urllib.error
import urllib.request

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.client.streamable_http import streamablehttp_client
except ImportError:  # MCP is an optional runtime extra.
    ClientSession = None
    StdioServerParameters = None
    stdio_client = None
    streamablehttp_client = None


@unittest.skipIf(ClientSession is None, "install the optional [mcp] extra to run transport tests")
class TestMCPStdioTransport(unittest.IsolatedAsyncioTestCase):
    async def test_initialize_list_tools_and_local_subtitle_import(self):
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "bilibili_study_mcp.server"],
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await asyncio.wait_for(session.initialize(), timeout=15)
                listing = await asyncio.wait_for(session.list_tools(), timeout=15)
                names = {tool.name for tool in listing.tools}
                self.assertTrue({
                    "get_video_info",
                    "get_video_pages",
                    "get_video_subtitle_tracks",
                    "get_video_transcript",
                    "search_transcript",
                    "get_video_storyboard",
                    "get_video_danmaku",
                    "get_video_comments",
                    "summarize_subtitle_excerpt_with_gemini",
                    "export_video_notes",
                    "export_video_subtitles",
                    "import_timestamped_subtitles",
                    "import_native_subtitle_json",
                    "get_subtitle_cache_status",
                    "start_bilibili_qr_login",
                    "poll_bilibili_qr_login",
                    "get_bilibili_account",
                    "logout_bilibili_account",
                    "list_bilibili_favorite_folders",
                    "list_bilibili_favorite_videos",
                    "list_bilibili_liked_videos",
                }.issubset(names))
                imported = await asyncio.wait_for(
                    session.call_tool(
                        "import_timestamped_subtitles",
                        {
                            "subtitle_text": (
                                "1\n00:00:01,250 --> 00:00:03,500\n函数\n\n"
                                "2\n00:00:04,000 --> 00:00:06,000\n文件"
                            ),
                            "input_format": "srt",
                            "query": "函数",
                        },
                    ),
                    timeout=15,
                )
                self.assertFalse(imported.isError)
                self.assertTrue(imported.content)
                native = await asyncio.wait_for(
                    session.call_tool(
                        "import_native_subtitle_json",
                        {
                            "subtitle_json": '{"body":[{"from":1.25,"to":2.5,"content":"原生字幕"}]}',
                            "query": "原生",
                        },
                    ),
                    timeout=15,
                )
                self.assertFalse(native.isError)
                self.assertTrue(native.content)


@unittest.skipIf(ClientSession is None or streamablehttp_client is None, "install the optional [mcp] extra to run transport tests")
class TestMCPStreamableHTTPTransport(unittest.IsolatedAsyncioTestCase):
    async def test_http_bearer_guard_initialize_list_tools_and_local_import(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        token = "test-only-mcp-token-0123456789abcdef"
        env = os.environ.copy()
        env["BILIBILI_MCP_PORT"] = str(port)
        env["MCP_BEARER_TOKEN"] = token
        process = subprocess.Popen(
            [
                sys.executable, "-m", "bilibili_study_mcp.server",
                "--transport", "streamable-http",
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        url = f"http://127.0.0.1:{port}/mcp"

        async def wait_for_server():
            for _ in range(100):
                if process.poll() is not None:
                    self.fail(f"HTTP MCP server exited early: {process.returncode}")
                try:
                    reader, writer = await asyncio.open_connection("127.0.0.1", port)
                    writer.close()
                    await writer.wait_closed()
                    return
                except OSError:
                    await asyncio.sleep(0.1)
            self.fail("HTTP MCP server did not start within 10 seconds")

        try:
            await wait_for_server()

            def unauthenticated_status():
                try:
                    with urllib.request.urlopen(url, timeout=3) as response:
                        return response.status
                except urllib.error.HTTPError as error:
                    return error.code

            status = await asyncio.to_thread(unauthenticated_status)
            self.assertEqual(status, 401)

            async with streamablehttp_client(
                url,
                headers={"Authorization": f"Bearer {token}"},
                timeout=15,
                sse_read_timeout=20,
            ) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    await asyncio.wait_for(session.initialize(), timeout=15)
                    listing = await asyncio.wait_for(session.list_tools(), timeout=15)
                    names = {tool.name for tool in listing.tools}
                    self.assertEqual(len(names), 21)
                    self.assertIn("import_native_subtitle_json", names)
                    self.assertIn("start_bilibili_qr_login", names)
                    self.assertIn("list_bilibili_favorite_videos", names)
                    self.assertIn("list_bilibili_liked_videos", names)
                    self.assertIn("get_video_storyboard", names)
                    self.assertIn("get_video_danmaku", names)
                    self.assertIn("get_video_comments", names)

                    result = await asyncio.wait_for(
                        session.call_tool(
                            "import_native_subtitle_json",
                            {
                                "subtitle_json": (
                                    '{"body":[{"from":1.25,"to":2.5,"content":"HTTP 本地验收"}]}'
                                ),
                                "query": "HTTP",
                            },
                        ),
                        timeout=15,
                    )
                    self.assertFalse(result.isError)
                    self.assertTrue(result.content)
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                await asyncio.to_thread(process.wait, timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                await asyncio.to_thread(process.wait, timeout=5)


if __name__ == "__main__":
    unittest.main()
