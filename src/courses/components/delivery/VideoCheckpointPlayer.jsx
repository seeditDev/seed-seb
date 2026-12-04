import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  FaPlay, FaPause, FaVolumeUp, FaVolumeMute,
  FaExpand, FaCompress, FaLock, FaCheckCircle,
  FaShieldAlt, FaExclamationTriangle
} from 'react-icons/fa';
import VideoCheckpointOverlay from './VideoCheckpointOverlay';
import ThirdPartyVideoNotice from '../../../components/common/ThirdPartyVideoNotice';
import { toast } from 'sonner';

const extractYouTubeId = (rawUrl) => {
  if (!rawUrl || typeof rawUrl !== 'string') return null;
  const trimmed = rawUrl.trim();
  const match = trimmed.match(
    /(?:youtu\.be\/|youtube(?:-nocookie)?\.com\/(?:embed\/|v\/|shorts\/|watch\?v=|watch\?.+&v=))([\w-]{11})/
  );
  if (match) return match[1];
  if (/^[a-zA-Z0-9_-]{11}$/.test(trimmed)) return trimmed;
  return null;
};

const isNativePlayableUrl = (url) => {
  if (!url || typeof url !== 'string') return false;
  if (extractYouTubeId(url)) return false;
  return /^https?:\/\/|^\/|^blob:|^data:video\//i.test(url.trim());
};

const VideoCheckpointPlayer = ({
  topic,
  topicProgress,
  onCheckpointPassed,
  onVideoComplete
}) => {
  const videoRef = useRef(null);
  const containerRef = useRef(null);

  const rawVideoUrl =
    topic?.videoUrl ||
    topic?.lessonContent?.videoUrl ||
    topic?.video?.url ||
    '';

  const youtubeId = useMemo(() => {
    if (topic?.youtubeVideoId) return extractYouTubeId(topic.youtubeVideoId) || topic.youtubeVideoId;
    if (topic?.youtube_id) return extractYouTubeId(topic.youtube_id) || topic.youtube_id;
    return extractYouTubeId(rawVideoUrl);
  }, [topic, rawVideoUrl]);

  const directVideoUrl = useMemo(() => {
    if (youtubeId) return '';
    return isNativePlayableUrl(rawVideoUrl) ? rawVideoUrl.trim() : '';
  }, [youtubeId, rawVideoUrl]);

  // Collect checkpoints from topic definition
  const checkpoints = useMemo(() => {
    const list = topic?.checkpoints || topic?.lessonContent?.midVideoCheckpoints || [];
    return [...list]
      .sort((a, b) => (a.timeSeconds || a.pauseAtTimestampSec || 0) - (b.timeSeconds || b.pauseAtTimestampSec || 0))
      .map((cp, idx) => ({
        checkpointId: cp.checkpointId || cp.id || `CP_${idx + 1}`,
        timeSeconds: cp.timeSeconds || cp.pauseAtTimestampSec || 120,
        type: cp.type || 'MCQ',
        question: cp.question || 'Quick Check Question',
        options: cp.options || [],
        correctAnswer: cp.correctAnswer ?? 'A',
        explanation: cp.explanation || '',
        required: cp.required !== false,
        pauseVideo: cp.pauseVideo !== false,
        blockSeek: cp.blockSeek !== false
      }));
  }, [topic]);

  const [passedCheckpoints, setPassedCheckpoints] = useState(() => {
    return topicProgress?.passedCheckpoints || [];
  });

  const currentAllowedTime = useMemo(() => {
    for (const cp of checkpoints) {
      if (cp.required && !passedCheckpoints.includes(cp.checkpointId)) {
        return cp.timeSeconds;
      }
    }
    return 999999;
  }, [checkpoints, passedCheckpoints]);

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(topic?.duration || 600);
  const [isMuted, setIsMuted] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState(1.0);
  const [activeCheckpoint, setActiveCheckpoint] = useState(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [videoError, setVideoError] = useState('');

  useEffect(() => {
    if (topicProgress?.passedCheckpoints) {
      setPassedCheckpoints(topicProgress.passedCheckpoints);
    }
  }, [topicProgress]);

  useEffect(() => {
    setIsPlaying(false);
    setCurrentTime(0);
    setActiveCheckpoint(null);
    setVideoError('');
  }, [topic?.topicId, directVideoUrl, youtubeId]);

  const safePlayVideo = async () => {
    const el = videoRef.current;
    if (!el) return;
    if (!directVideoUrl || el.error || el.networkState === 3) {
      setIsPlaying(false);
      setVideoError('Video source is unavailable or unsupported in this browser.');
      toast.error('Video playback unavailable', {
        description: 'No supported direct video source was found for this lesson. Try switching to Text Mode.'
      });
      return;
    }
    try {
      await el.play();
      setIsPlaying(true);
    } catch (err) {
      setIsPlaying(false);
      if (err?.name === 'NotSupportedError') {
        setVideoError('No supported video source is available for HTML5 playback.');
        toast.error('Unsupported video source', {
          description: 'Please switch to Text Mode or check your network connection.'
        });
      }
    }
  };

  // Video Time Update Monitor (Checkpoint Trigger)
  const handleTimeUpdate = () => {
    if (!videoRef.current) return;
    const curr = videoRef.current.currentTime;
    setCurrentTime(curr);

    for (const cp of checkpoints) {
      if (cp.required && !passedCheckpoints.includes(cp.checkpointId)) {
        if (curr >= cp.timeSeconds) {
          videoRef.current.pause();
          videoRef.current.currentTime = cp.timeSeconds;
          setIsPlaying(false);
          setActiveCheckpoint(cp);
          break;
        }
      }
    }
  };

  // Controlled Seeking: Block scrubbing forward past currentAllowedTime
  const handleSeeking = () => {
    if (!videoRef.current) return;
    if (videoRef.current.currentTime > currentAllowedTime + 1) {
      videoRef.current.currentTime = currentAllowedTime;
      toast.warning('Forward scrubbing locked', {
        description: 'Complete the upcoming checkpoint to unlock forward video content.'
      });
    }
  };

  const handleTogglePlay = () => {
    if (!videoRef.current) return;
    if (isPlaying) {
      videoRef.current.pause();
      setIsPlaying(false);
    } else {
      if (activeCheckpoint) return;
      safePlayVideo();
    }
  };

  const handleSeekSlider = (e) => {
    const target = parseFloat(e.target.value);
    if (target > currentAllowedTime + 1) {
      toast.warning('Forward scrubbing locked', {
        description: 'Complete the checkpoint question first.'
      });
      if (videoRef.current) videoRef.current.currentTime = currentAllowedTime;
      return;
    }
    if (videoRef.current) {
      videoRef.current.currentTime = target;
      setCurrentTime(target);
    }
  };

  const handleSpeedCycle = () => {
    const speeds = [1.0, 1.25, 1.5, 2.0, 0.75];
    const next = speeds[(speeds.indexOf(playbackSpeed) + 1) % speeds.length];
    setPlaybackSpeed(next);
    if (videoRef.current) videoRef.current.playbackRate = next;
  };

  const handleToggleMute = () => {
    if (!videoRef.current) return;
    videoRef.current.muted = !isMuted;
    setIsMuted(!isMuted);
  };

  const handleToggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!isFullscreen) {
      if (containerRef.current.requestFullscreen) {
        containerRef.current.requestFullscreen();
      }
      setIsFullscreen(true);
    } else {
      if (document.exitFullscreen) {
        document.exitFullscreen();
      }
      setIsFullscreen(false);
    }
  };

  const handleCheckpointPass = () => {
    if (!activeCheckpoint) return;
    const cpId = activeCheckpoint.checkpointId;
    const updated = [...passedCheckpoints, cpId];
    setPassedCheckpoints(updated);
    setActiveCheckpoint(null);

    let nextAllowed = duration;
    for (const cp of checkpoints) {
      if (cp.required && !updated.includes(cp.checkpointId)) {
        nextAllowed = cp.timeSeconds;
        break;
      }
    }

    onCheckpointPassed?.(cpId, nextAllowed);

    if (!youtubeId) {
      setTimeout(() => {
        if (videoRef.current && directVideoUrl && !videoError) {
          safePlayVideo();
        }
      }, 400);
    }
  };

  const formatTime = (secs) => {
    if (isNaN(secs)) return '00:00';
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60);
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const youtubeWatchUrl = youtubeId ? `https://www.youtube.com/watch?v=${youtubeId}` : undefined;
  const allCheckpointsPassed = checkpoints.every((cp) => !cp.required || passedCheckpoints.includes(cp.checkpointId));

  return (
    <div className="video-delivery-container" ref={containerRef}>
      {/* Mandatory Third-Party / YouTube Attribution & Free-Access Notice rendered before every video */}
      <ThirdPartyVideoNotice watchUrl={youtubeWatchUrl} />

      <div className="video-player-canvas">
        {youtubeId ? (
          <iframe
            className="main-instructor-video"
            src={`https://www.youtube-nocookie.com/embed/${youtubeId}?rel=0&modestbranding=1`}
            title={topic?.title || 'YouTube Video Lecture'}
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
            allowFullScreen
            style={{ width: '100%', height: '100%', border: 'none' }}
          />
        ) : directVideoUrl && !videoError ? (
          <video
            ref={videoRef}
            src={directVideoUrl}
            className="main-instructor-video"
            onTimeUpdate={handleTimeUpdate}
            onSeeking={handleSeeking}
            onSeeked={handleSeeking}
            onLoadedMetadata={() => {
              if (videoRef.current) setDuration(videoRef.current.duration || duration);
            }}
            onError={() => {
              setIsPlaying(false);
              setVideoError('Unable to load the lesson video source. It may be unavailable or in an unsupported format.');
            }}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}
            onEnded={() => {
              setIsPlaying(false);
              onVideoComplete?.();
            }}
            playsInline
          />
        ) : (
          <div
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              textAlign: 'center',
              padding: '2rem',
              color: '#cbd5e1',
              gap: '0.65rem',
            }}
          >
            <FaExclamationTriangle style={{ fontSize: '2rem', color: '#f59e0b' }} />
            <div style={{ fontWeight: 700, fontSize: '1rem', color: '#f8fafc' }}>
              Video Source Unavailable
            </div>
            <div style={{ fontSize: '0.86rem', maxWidth: '420px', color: '#94a3b8' }}>
              {videoError || 'This topic currently has no playable stream configured. Please use Text Mode to study the full written lesson.'}
            </div>
          </div>
        )}

        {/* Checkpoint Markers on Timeline (direct HTML5 video mode) */}
        {!youtubeId && directVideoUrl && !videoError && (
          <div className="video-checkpoint-pins-layer">
            {checkpoints.map((cp) => {
              const pct = duration > 0 ? (cp.timeSeconds / duration) * 100 : 0;
              const isPassed = passedCheckpoints.includes(cp.checkpointId);
              return (
                <div
                  key={cp.checkpointId}
                  className={`checkpoint-timeline-pin ${isPassed ? 'passed' : 'locked'}`}
                  style={{ left: `${pct}%` }}
                  title={`Checkpoint at ${formatTime(cp.timeSeconds)}: ${isPassed ? 'Passed' : 'Locked'}`}
                >
                  {isPassed ? <FaCheckCircle /> : <FaLock />}
                </div>
              );
            })}
          </div>
        )}

        {/* Mid-Video Active Checkpoint Overlay */}
        {activeCheckpoint && (
          <VideoCheckpointOverlay
            checkpoint={activeCheckpoint}
            onPass={handleCheckpointPass}
          />
        )}
      </div>

      {/* Control Bar: Native scrubber for direct video, checkpoint/completion bar for YouTube */}
      {youtubeId ? (
        <div className="video-control-bar">
          <div className="video-controls-row" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
            <div className="ctrl-left" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
              {checkpoints.map((cp, idx) => {
                const isPassed = passedCheckpoints.includes(cp.checkpointId);
                return (
                  <button
                    key={cp.checkpointId}
                    type="button"
                    onClick={() => !isPassed && setActiveCheckpoint(cp)}
                    className="speed-badge-btn"
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.35rem',
                      opacity: isPassed ? 0.75 : 1,
                    }}
                  >
                    {isPassed ? <FaCheckCircle /> : <FaLock />}
                    <span>Checkpoint {idx + 1}</span>
                  </button>
                );
              })}
            </div>
            <div className="ctrl-right">
              <button
                type="button"
                className="speed-badge-btn"
                onClick={() => {
                  if (!allCheckpointsPassed && checkpoints.length > 0) {
                    const nextCp = checkpoints.find((cp) => cp.required && !passedCheckpoints.includes(cp.checkpointId));
                    if (nextCp) setActiveCheckpoint(nextCp);
                    toast.info('Complete the video checkpoint before marking the lecture finished.');
                    return;
                  }
                  onVideoComplete?.();
                  toast.success('Video lecture marked completed!');
                }}
              >
                <FaCheckCircle style={{ marginRight: '0.35rem' }} />
                Mark Lecture Watched
              </button>
              <button className="video-btn fs-btn" onClick={handleToggleFullscreen} title="Toggle Fullscreen">
                {isFullscreen ? <FaCompress /> : <FaExpand />}
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="video-control-bar">
          <div className="video-progress-wrapper">
            <input
              type="range"
              min="0"
              max={duration || 100}
              step="0.5"
              value={currentTime}
              onChange={handleSeekSlider}
              disabled={!directVideoUrl || Boolean(videoError)}
              className="video-seek-slider"
            />
            <div
              className="seek-allowed-range"
              style={{ width: `${Math.min(100, (currentAllowedTime / (duration || 1)) * 100)}%` }}
              title="Unlocked content range"
            />
          </div>

          <div className="video-controls-row">
            <div className="ctrl-left">
              <button
                className="video-btn play-btn"
                onClick={handleTogglePlay}
                disabled={!directVideoUrl || Boolean(videoError)}
                title={isPlaying ? 'Pause' : 'Play'}
              >
                {isPlaying ? <FaPause /> : <FaPlay />}
              </button>
              <button
                className="video-btn mute-btn"
                onClick={handleToggleMute}
                disabled={!directVideoUrl || Boolean(videoError)}
                title="Volume"
              >
                {isMuted ? <FaVolumeMute /> : <FaVolumeUp />}
              </button>
              <span className="video-timestamp">
                {formatTime(currentTime)} <span className="ts-sep">/</span> {formatTime(duration)}
              </span>
            </div>

            <div className="ctrl-right">
              {currentAllowedTime < duration && directVideoUrl && !videoError && (
                <span className="controlled-seek-badge">
                  <FaShieldAlt /> Controlled Seeking Active
                </span>
              )}
              <button
                className="speed-badge-btn"
                onClick={handleSpeedCycle}
                disabled={!directVideoUrl || Boolean(videoError)}
                title="Playback Speed"
              >
                {playbackSpeed}x
              </button>
              <button className="video-btn fs-btn" onClick={handleToggleFullscreen} title="Toggle Fullscreen">
                {isFullscreen ? <FaCompress /> : <FaExpand />}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default VideoCheckpointPlayer;
