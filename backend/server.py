from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import yt_dlp
import asyncio
from concurrent.futures import ThreadPoolExecutor
import re
import requests

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Thread pool for blocking operations
executor = ThreadPoolExecutor(max_workers=4)

# Define Models
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

class VideoInfoRequest(BaseModel):
    url: str

class VideoFormat(BaseModel):
    format_id: str
    quality: str
    ext: str
    filesize: Optional[int] = None
    filesize_approx: Optional[int] = None
    format_note: Optional[str] = None
    vcodec: Optional[str] = None
    acodec: Optional[str] = None
    resolution: Optional[str] = None
    tbr: Optional[float] = None

class VideoInfo(BaseModel):
    title: str
    thumbnail: Optional[str] = None
    duration: Optional[int] = None
    uploader: Optional[str] = None
    formats: List[VideoFormat]

def format_filesize(size):
    """Convert bytes to human-readable format"""
    if not size:
        return "Unknown"
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"

def get_video_info(url: str):
    """Extract video information using yt-dlp"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            # Filter and organize formats
            video_formats = []
            audio_formats = []
            
            for fmt in info.get('formats', []):
                format_id = fmt.get('format_id')
                ext = fmt.get('ext')
                vcodec = fmt.get('vcodec', 'none')
                acodec = fmt.get('acodec', 'none')
                resolution = fmt.get('resolution', 'audio only')
                filesize = fmt.get('filesize') or fmt.get('filesize_approx')
                format_note = fmt.get('format_note', '')
                height = fmt.get('height')
                tbr = fmt.get('tbr')
                
                # Video formats with audio
                if vcodec != 'none' and acodec != 'none' and height:
                    quality = f"{height}p"
                    video_formats.append(VideoFormat(
                        format_id=format_id,
                        quality=quality,
                        ext=ext,
                        filesize=filesize,
                        format_note=format_note,
                        vcodec=vcodec,
                        acodec=acodec,
                        resolution=resolution,
                        tbr=tbr
                    ))
                # Audio only formats
                elif vcodec == 'none' and acodec != 'none':
                    if 'audio' in format_note.lower() or ext in ['m4a', 'webm', 'mp3']:
                        quality = f"Audio ({fmt.get('abr', 'Unknown')} kbps)" if fmt.get('abr') else "Audio"
                        audio_formats.append(VideoFormat(
                            format_id=format_id,
                            quality=quality,
                            ext=ext,
                            filesize=filesize,
                            format_note=format_note,
                            vcodec=vcodec,
                            acodec=acodec,
                            resolution="audio only",
                            tbr=tbr
                        ))
            
            # Sort video formats by quality (height)
            video_formats.sort(key=lambda x: int(x.quality.replace('p', '')), reverse=True)
            
            # Deduplicate and get best formats
            seen_qualities = set()
            unique_video_formats = []
            for fmt in video_formats:
                if fmt.quality not in seen_qualities:
                    seen_qualities.add(fmt.quality)
                    unique_video_formats.append(fmt)
            
            # Get best audio format
            best_audio = audio_formats[0] if audio_formats else None
            if best_audio:
                best_audio.quality = "MP3 Audio"
                unique_video_formats.append(best_audio)
            
            return VideoInfo(
                title=info.get('title', 'Unknown'),
                thumbnail=info.get('thumbnail'),
                duration=info.get('duration'),
                uploader=info.get('uploader'),
                formats=unique_video_formats
            )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error extracting video info: {str(e)}")

def download_video_generator(url: str, format_id: str):
    """Generator to stream video download using yt-dlp"""
    import tempfile
    import os
    import uuid
    
    try:
        # Create a unique temp file path (don't create the file yet)
        temp_dir = tempfile.gettempdir()
        unique_id = str(uuid.uuid4())
        temp_path = os.path.join(temp_dir, f"ytdl_{unique_id}")
        
        try:
            # Download the video to temp file using yt-dlp with ffmpeg post-processing
            ydl_opts = {
                'format': format_id,
                'quiet': True,
                'no_warnings': True,
                'outtmpl': temp_path,
                'postprocessors': [{
                    'key': 'FFmpegVideoConvertor',
                    'preferedformat': 'mp4',
                }],
                'ffmpeg_location': '/usr/bin/ffmpeg',
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            
            # Check if file was downloaded
            if not os.path.exists(temp_path):
                raise Exception("Failed to download video - file not created")
            
            file_size = os.path.getsize(temp_path)
            if file_size == 0:
                raise Exception("Downloaded file is empty")
            
            # Stream the downloaded file
            chunk_size = 1024 * 1024  # 1MB chunks
            with open(temp_path, 'rb') as video_file:
                while True:
                    chunk = video_file.read(chunk_size)
                    if not chunk:
                        break
                    yield chunk
        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except:
                    pass
                    
    except Exception as e:
        logger.error(f"Error downloading video: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Error downloading video: {str(e)}")

# Routes
@api_router.get("/")
async def root():
    return {"message": "YouTube Downloader API"}

@api_router.post("/video-info", response_model=VideoInfo)
async def fetch_video_info(request: VideoInfoRequest):
    """Fetch video information and available formats"""
    loop = asyncio.get_event_loop()
    try:
        video_info = await loop.run_in_executor(executor, get_video_info, request.url)
        return video_info
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@api_router.get("/download")
async def download_video(url: str, format_id: str, title: str = "video"):
    """Stream video download directly to user"""
    try:
        # Get format info first to determine content type
        ydl_opts = {
            'format': format_id,
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            # Find the format
            selected_format = None
            for fmt in info.get('formats', []):
                if fmt.get('format_id') == format_id:
                    selected_format = fmt
                    break
            
            if not selected_format:
                raise HTTPException(status_code=404, detail="Format not found")
            
            # Determine file extension and content type
            ext = selected_format.get('ext', 'mp4')
            vcodec = selected_format.get('vcodec', 'none')
            
            # Sanitize filename
            safe_title = re.sub(r'[^\w\s-]', '', title).strip().replace(' ', '_')
            
            # Set appropriate content type
            if vcodec == 'none':
                # Audio only
                content_type = "audio/webm" if ext == "webm" else "audio/mpeg"
                filename = f"{safe_title}.{ext}"
            else:
                # Video
                content_type = "video/mp4" if ext == "mp4" else f"video/{ext}"
                filename = f"{safe_title}.{ext}"
        
        return StreamingResponse(
            download_video_generator(url, format_id),
            media_type=content_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Accept-Ranges": "bytes",
                "Cache-Control": "no-cache"
            }
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    
    return status_checks

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
    executor.shutdown(wait=False)