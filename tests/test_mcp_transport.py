import asyncio
import sys
import unittest

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:  # MCP is an optional runtime extra.
    ClientSession = None
    StdioServerParameters = None
    stdio_client = None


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
                    "export_video_notes",
                    "export_video_subtitles",
                    "import_timestamped_subtitles",
                    "import_native_subtitle_json",
                    "get_subtitle_cache_status",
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


if __name__ == "__main__":
    unittest.main()
