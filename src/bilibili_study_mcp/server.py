"""Optional MCP SDK transport. Stdio by default; local-only HTTP for development."""
import os
import argparse
from .client import HttpClient
from .core import StudyError
from .service import StudyService


def build_server(service):
    from mcp.server.fastmcp import FastMCP
    mcp=FastMCP("B站学习助手 · 原生字幕实验版",host="127.0.0.1",port=8765)
    def call(fn,*args,**kwargs):
        try:
            return fn(*args,**kwargs)
        except StudyError as e:
            return e.result()
        except Exception:
            return {"status": "internal_error", "message": "内部错误；详细异常未对外暴露"}
    @mcp.tool()
    def get_video_info(video:str)->dict:
        """读取可访问的 B站视频基本信息。"""
        return call(service.get_video_info,video)
    @mcp.tool()
    def get_video_pages(video:str,offset:int=0,limit:int=100)->dict:
        """分页列出视频分P。"""
        return call(service.get_video_pages,video,offset,limit)
    @mcp.tool()
    def get_video_subtitle_tracks(video:str,page:int|None=None)->dict:
        """查询字幕轨道，不返回带签名的字幕链接。"""
        return call(service.get_video_subtitle_tracks,video,page)
    @mcp.tool()
    def get_video_transcript(video:str,page:int|None=None,language:str|None=None,max_segments:int=100,offset:int=0,start_seconds:float|None=None,end_seconds:float|None=None)->dict:
        """分页读取有权访问的字幕片段，保留时间戳。"""
        return call(service.get_video_transcript,video,page,language,max_segments,offset,start_seconds,end_seconds)
    @mcp.tool()
    def search_transcript(video:str,query:str,page:int|None=None,language:str|None=None,max_results:int=20,context:int=1)->dict:
        """关键词搜索、上下文与原视频时间定位。"""
        return call(service.search_transcript,video,query,page,language,max_results,context)
    @mcp.tool()
    def export_video_notes(video:str,page:int|None=None,language:str|None=None,offset:int=0,max_segments:int=100)->dict:
        """输出分页字幕片段供学习笔记整理，不自动生成全文。"""
        return call(service.export_video_notes,video,page,language,offset,max_segments)
    @mcp.tool()
    def export_video_subtitles(video:str,page:int|None=None,language:str|None=None,output_format:str="srt",offset:int=0,max_segments:int=100)->dict:
        """将有权访问的字幕分页导出为 SRT 或 WebVTT。"""
        return call(service.export_video_subtitles,video,page,language,output_format,offset,max_segments)
    @mcp.tool()
    def import_timestamped_subtitles(subtitle_text:str,query:str|None=None,max_segments:int=100,offset:int=0,input_format:str="srt")->dict:
        """导入用户提供的 SRT 或 WebVTT 字幕。"""
        return call(service.import_timestamped_subtitles,subtitle_text,query,max_segments,offset,input_format)
    @mcp.tool()
    def import_native_subtitle_json(subtitle_json:str,query:str|None=None,max_segments:int=100,offset:int=0)->dict:
        """导入用户有权取得的 B站原生字幕 JSON 文件，不访问网络。"""
        return call(service.import_native_subtitle_json,subtitle_json,query,max_segments,offset)
    @mcp.tool()
    def get_subtitle_cache_status()->dict:
        """查看当前进程内缓存统计，不返回视频或账号数据。"""
        return call(service.cache_status)
    return mcp


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport",choices=["stdio","streamable-http"],default="stdio")
    args=parser.parse_args()
    client=HttpClient(sessdata=os.environ.get("BILIBILI_SESSDATA"))
    service=StudyService(client,enable_protobuf=os.environ.get("BILIBILI_ENABLE_PROTOBUF")=="1")
    try:
        server=build_server(service)
    except ImportError:
        parser.exit(2,"请先安装 MCP SDK：python -m pip install -e '.[mcp]'\n")
    server.run(transport=args.transport)

if __name__=="__main__":
    main()
