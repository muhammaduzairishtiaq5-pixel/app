import { useState } from "react";
import "@/App.css";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Loader2, Download, Video, Music, AlertCircle } from "lucide-react";
import { toast } from "sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [videoInfo, setVideoInfo] = useState(null);
  const [downloading, setDownloading] = useState({});

  const formatFilesize = (size) => {
    if (!size) return "Unknown";
    const units = ['B', 'KB', 'MB', 'GB'];
    let unitIndex = 0;
    let fileSize = size;
    
    while (fileSize >= 1024 && unitIndex < units.length - 1) {
      fileSize /= 1024;
      unitIndex++;
    }
    
    return `${fileSize.toFixed(1)} ${units[unitIndex]}`;
  };

  const formatDuration = (seconds) => {
    if (!seconds) return "Unknown";
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;
    return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
  };

  const handleFetchInfo = async () => {
    if (!url.trim()) {
      toast.error("Please enter a YouTube URL");
      return;
    }

    setLoading(true);
    setVideoInfo(null);
    
    try {
      const response = await axios.post(`${API}/video-info`, { url });
      setVideoInfo(response.data);
      toast.success("Video information fetched successfully!");
    } catch (error) {
      console.error("Error fetching video info:", error);
      toast.error(error.response?.data?.detail || "Failed to fetch video information");
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (formatId, format) => {
    setDownloading(prev => ({ ...prev, [formatId]: true }));
    
    try {
      const downloadUrl = `${API}/download?url=${encodeURIComponent(url)}&format_id=${formatId}&title=${encodeURIComponent(videoInfo.title)}`;
      
      toast.info("Preparing download...");
      
      // Fetch the file
      const response = await fetch(downloadUrl);
      
      if (!response.ok) {
        throw new Error(`Download failed: ${response.statusText}`);
      }
      
      // Get the blob
      const blob = await response.blob();
      
      // Determine file extension
      const ext = format.quality.includes("Audio") ? "mp3" : format.ext || "mp4";
      const filename = `${videoInfo.title}.${ext}`;
      
      // Create object URL and trigger download
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      
      // Clean up the blob URL
      window.URL.revokeObjectURL(blobUrl);
      
      toast.success("Download complete!");
    } catch (error) {
      console.error("Error downloading video:", error);
      toast.error(error.message || "Failed to download video");
    } finally {
      setDownloading(prev => ({ ...prev, [formatId]: false }));
    }
  };

  return (
    <div className="app-container">
      <div className="hero-section">
        <div className="content-wrapper">
          <div className="header-section">
            <div className="icon-wrapper">
              <Video className="header-icon" />
            </div>
            <h1 className="main-title">YouTube Downloader</h1>
            <p className="subtitle">Download your favorite YouTube videos in any quality</p>
          </div>

          <Card className="download-card" data-testid="download-card">
            <CardHeader>
              <CardTitle>Enter YouTube URL</CardTitle>
              <CardDescription>Paste the link to the video you want to download</CardDescription>
            </CardHeader>
            <CardContent className="card-content-spacing">
              <div className="input-group">
                <Input
                  data-testid="youtube-url-input"
                  type="text"
                  placeholder="https://www.youtube.com/watch?v=..."
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleFetchInfo()}
                  className="url-input"
                />
                <Button
                  data-testid="fetch-info-button"
                  onClick={handleFetchInfo}
                  disabled={loading}
                  className="fetch-button"
                >
                  {loading ? (
                    <>
                      <Loader2 className="animate-spin mr-2" size={18} />
                      Fetching...
                    </>
                  ) : (
                    "Fetch Video Info"
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>

          {videoInfo && (
            <div className="video-info-section" data-testid="video-info-section">
              <Card className="info-card">
                <div className="info-card-content">
                  {videoInfo.thumbnail && (
                    <div className="thumbnail-wrapper">
                      <img
                        src={videoInfo.thumbnail}
                        alt={videoInfo.title}
                        className="thumbnail"
                        data-testid="video-thumbnail"
                      />
                    </div>
                  )}
                  <div className="video-details">
                    <h2 className="video-title" data-testid="video-title">{videoInfo.title}</h2>
                    <div className="video-meta">
                      {videoInfo.uploader && (
                        <span className="meta-item" data-testid="video-uploader">👤 {videoInfo.uploader}</span>
                      )}
                      {videoInfo.duration && (
                        <span className="meta-item" data-testid="video-duration">⏱️ {formatDuration(videoInfo.duration)}</span>
                      )}
                    </div>
                  </div>
                </div>
              </Card>

              <div className="formats-section">
                <h3 className="formats-title">Available Formats</h3>
                <div className="formats-grid" data-testid="formats-grid">
                  {videoInfo.formats.map((format) => (
                    <Card key={format.format_id} className="format-card">
                      <CardContent className="format-card-content">
                        <div className="format-info">
                          <div className="format-header">
                            {format.quality.includes("Audio") ? (
                              <Music className="format-icon audio-icon" />
                            ) : (
                              <Video className="format-icon video-icon" />
                            )}
                            <span className="format-quality" data-testid={`format-quality-${format.format_id}`}>
                              {format.quality}
                            </span>
                          </div>
                          <div className="format-details">
                            <Badge variant="secondary" className="format-badge">
                              {format.ext.toUpperCase()}
                            </Badge>
                            {format.filesize && (
                              <span className="format-size" data-testid={`format-size-${format.format_id}`}>
                                {formatFilesize(format.filesize)}
                              </span>
                            )}
                          </div>
                        </div>
                        <Button
                          data-testid={`download-button-${format.format_id}`}
                          onClick={() => handleDownload(format.format_id, format)}
                          disabled={downloading[format.format_id]}
                          className="download-button"
                          size="sm"
                        >
                          {downloading[format.format_id] ? (
                            <>
                              <Loader2 className="animate-spin mr-2" size={16} />
                              Downloading...
                            </>
                          ) : (
                            <>
                              <Download size={16} className="mr-2" />
                              Download
                            </>
                          )}
                        </Button>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </div>
            </div>
          )}

          {!videoInfo && !loading && (
            <div className="empty-state" data-testid="empty-state">
              <AlertCircle className="empty-icon" />
              <p className="empty-text">Enter a YouTube URL above to get started</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;