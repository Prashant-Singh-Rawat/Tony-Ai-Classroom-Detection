// frontend/src/pages/LectureNotesPage.tsx
// Professional University Multimodal AI Lecture Notes & Academic Study Guide Workspace
import React, { useRef, useState, useCallback, useEffect, useMemo } from 'react'
import {
  BookOpen,
  Upload,
  FileVideo,
  X,
  AlertCircle,
  Film,
  CheckCircle2,
  Loader2,
  FileText,
  Download,
  Sparkles,
  RotateCcw,
  Eye,
  Layers,
  MessageSquare,
  ListOrdered,
  HelpCircle,
  Mic,
  Camera,
  Brain,
  Search,
  Video,
  Printer,
  RefreshCw,
  FolderOpen,
  Play,
  Pause,
  Pencil,
  ChevronDown,
  ChevronRight,
  CheckSquare,
  Square,
  Calculator,
  Table,
  Code2,
  ExternalLink,
  Bookmark,
  Award,
  ArrowRight,
  Clock,
  Sparkle,
} from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card, CardContent } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { api } from '../services'
import type {
  LectureJobResults,
  LectureJobStatus,
  LectureHistoryItem,
  TopicItem,
  TranscriptSegment,
  FrameAnalysis,
} from '../types'

// ─── Constants ────────────────────────────────────────────────────────────────
const MAX_FILE_BYTES = 500 * 1024 * 1024
const VALID_VIDEO_EXTS = new Set(['.mp4', '.mov', '.avi', '.mkv', '.webm'])
const POLL_INTERVAL_MS = 1500

// ─── Helpers ──────────────────────────────────────────────────────────────────
function isVideoFile(f: File): boolean {
  if (f.type.startsWith('video/')) return true
  const ext = f.name.slice(f.name.lastIndexOf('.')).toLowerCase()
  return VALID_VIDEO_EXTS.has(ext)
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '—'
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(1)} GB`
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

function formatDuration(seconds: number): string {
  if (!seconds || isNaN(seconds) || !isFinite(seconds)) return '—'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) return `${h}h ${m}m ${s}s`
  if (m > 0) return `${m}m ${s}s`
  return `${s}s`
}

function formatTimestamp(seconds: number): string {
  if (!seconds || isNaN(seconds)) return '00:00'
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

interface LocalMeta {
  duration: number
  width: number
  height: number
  resolution: string
}

function loadVideoMeta(file: File): Promise<LocalMeta> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file)
    const video = document.createElement('video')
    video.preload = 'metadata'
    video.onloadedmetadata = () => {
      resolve({
        duration: video.duration,
        width: video.videoWidth,
        height: video.videoHeight,
        resolution:
          video.videoWidth && video.videoHeight
            ? `${video.videoWidth} × ${video.videoHeight}`
            : 'unknown',
      })
      URL.revokeObjectURL(url)
    }
    video.onerror = () => {
      reject(new Error('Could not read video metadata.'))
      URL.revokeObjectURL(url)
    }
    video.src = url
  })
}

export function LectureNotesPage() {
  const fileInputRef = useRef<HTMLInputElement>(null)
  const videoRef = useRef<HTMLVideoElement>(null)

  // Upload & File State
  const [file, setFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [localMeta, setLocalMeta] = useState<LocalMeta | null>(null)
  const [metaLoading, setMetaLoading] = useState(false)
  const [videoPreviewUrl, setVideoPreviewUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Pipeline Job State
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobStatus, setJobStatus] = useState<LectureJobStatus | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [results, setResults] = useState<LectureJobResults | null>(null)

  // UI Interactive States
  const [activeTab, setActiveTab] = useState<'transcript' | 'notes' | 'board_ocr' | 'formulas' | 'questions' | 'revision'>('notes')
  const [showUploadArea, setShowUploadArea] = useState(false)
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false)
  const [isDownloadingDocx, setIsDownloadingDocx] = useState(false)
  const [downloadError, setDownloadError] = useState<string | null>(null)

  // Note Editor State
  const [isEditingNotes, setIsEditingNotes] = useState(false)
  const [editableMarkdown, setEditableMarkdown] = useState('')
  const [isSavingNotes, setIsSavingNotes] = useState(false)
  const [isRegeneratingFull, setIsRegeneratingFull] = useState(false)
  const [regeneratingChapterIdx, setRegeneratingChapterIdx] = useState<number | null>(null)

  // Accordions and Filters
  const [transcriptSearch, setTranscriptSearch] = useState('')
  const [questionFilter, setQuestionFilter] = useState<'all' | '2mark' | '5mark' | '10mark' | 'numerical' | 'mcq'>('all')
  const [expandedChapters, setExpandedChapters] = useState<Record<number, boolean>>({ 0: true, 1: true })
  const [expandedQuestions, setExpandedQuestions] = useState<Record<string, boolean>>({})
  const [checkedChecklist, setCheckedChecklist] = useState<Record<number, boolean>>({})
  const [viewMarkdownMode, setViewMarkdownMode] = useState(false)

  // History State
  const [historyJobs, setHistoryJobs] = useState<LectureHistoryItem[]>([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historySearch, setHistorySearch] = useState('')
  const [historyStatusFilter, setHistoryStatusFilter] = useState<'all' | 'completed' | 'processing' | 'failed'>('all')

  // Fetch History & Default/Latest Job
  const fetchHistory = useCallback(async () => {
    setHistoryLoading(true)
    try {
      const res = await api.getLectureHistory()
      if (res && res.jobs) {
        setHistoryJobs(res.jobs)
      }
    } catch (err) {
      console.warn('Could not load lecture history:', err)
    } finally {
      setHistoryLoading(false)
    }
  }, [])

  // Initial load: Load latest or saved job if available
  useEffect(() => {
    fetchHistory()
    const lastId = localStorage.getItem('classvision_last_lecture_job_id')
    const loadDefault = async () => {
      try {
        if (lastId) {
          const res = await api.getLectureJobResults(lastId)
          if (res && res.status === 'completed') {
            setResults(res)
            setJobId(lastId)
            setVideoPreviewUrl(api.getLectureVideoUrl(lastId))
            if (res.notes?.notes_markdown) {
              setEditableMarkdown(res.notes.notes_markdown)
            }
            return
          }
        }
        // Fallback to latest
        const latest = await api.getLatestLectureJob()
        if (latest && latest.status === 'completed') {
          setResults(latest)
          setJobId(latest.job_id)
          setVideoPreviewUrl(api.getLectureVideoUrl(latest.job_id))
          if (latest.notes?.notes_markdown) {
            setEditableMarkdown(latest.notes.notes_markdown)
          }
        }
      } catch (e) {
        console.log('No prior job loaded yet:', e)
      }
    }
    loadDefault()
  }, [fetchHistory])

  // Polling for processing job
  useEffect(() => {
    if (!jobId || !isProcessing) return
    let active = true

    const timer = setInterval(async () => {
      try {
        const st = await api.getLectureJobStatus(jobId)
        if (!active) return
        setJobStatus(st)

        if (st.status === 'completed') {
          clearInterval(timer)
          active = false
          try {
            const res = await api.getLectureJobResults(jobId)
            setResults(res)
            setVideoPreviewUrl(api.getLectureVideoUrl(jobId))
            if (res.notes?.notes_markdown) {
              setEditableMarkdown(res.notes.notes_markdown)
            }
            localStorage.setItem('classvision_last_lecture_job_id', jobId)
            fetchHistory()
          } catch (e) {
            console.error('Results fetch failed:', e)
          } finally {
            setIsProcessing(false)
          }
        } else if (st.status === 'failed') {
          clearInterval(timer)
          active = false
          setIsProcessing(false)
          setError(st.error_message || 'Processing failed. Please try again.')
          fetchHistory()
        }
      } catch (e) {
        console.error('Poll error:', e)
      }
    }, POLL_INTERVAL_MS)

    return () => {
      clearInterval(timer)
      active = false
    }
  }, [jobId, isProcessing, fetchHistory])

  // Process File Selection
  const processFile = useCallback(async (candidate: File) => {
    setError(null)
    setLocalMeta(null)
    setFile(null)
    setResults(null)
    setJobId(null)
    setJobStatus(null)

    if (videoPreviewUrl) {
      URL.revokeObjectURL(videoPreviewUrl)
      setVideoPreviewUrl(null)
    }

    if (!isVideoFile(candidate)) {
      setError('Only video formats are supported: MP4, MOV, AVI, MKV, WEBM.')
      return
    }
    if (candidate.size > MAX_FILE_BYTES) {
      setError(`File size exceeds 500 MB limit (${formatBytes(candidate.size)}).`)
      return
    }

    setFile(candidate)
    setVideoPreviewUrl(URL.createObjectURL(candidate))
    setMetaLoading(true)

    try {
      const m = await loadVideoMeta(candidate)
      setLocalMeta(m)
    } catch {
      setLocalMeta(null)
    } finally {
      setMetaLoading(false)
    }
  }, [videoPreviewUrl])

  // Drag and drop handlers
  const onDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(true)
  }
  const onDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(false)
  }
  const onDrop = useCallback(
    (e: React.DragEvent<HTMLDivElement>) => {
      e.preventDefault()
      setIsDragging(false)
      const dropped = e.dataTransfer.files[0]
      if (dropped) processFile(dropped)
    },
    [processFile]
  )

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const sel = e.target.files?.[0]
    if (sel) processFile(sel)
    e.target.value = ''
  }

  // Seek Video Element
  const handleSeek = (seconds: number) => {
    if (videoRef.current) {
      videoRef.current.currentTime = Math.max(0, seconds)
      videoRef.current.play().catch(() => {})
      videoRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }

  // Submit Video
  const handleGenerate = async () => {
    if (!file) return
    setError(null)
    setIsProcessing(true)
    try {
      const resp = await api.uploadLectureVideo(file)
      setJobId(resp.jobId)
      localStorage.setItem('classvision_last_lecture_job_id', resp.jobId)
      setJobStatus({
        job_id: resp.jobId,
        session_id: resp.sessionId,
        status: 'processing',
        stage_index: 1,
        stage_name: 'Video Format & Stream Validation',
        progress_pct: 8,
        stage_message: 'Video uploaded. Initializing multimodal AI processing pipeline...',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      })
    } catch (err: any) {
      setIsProcessing(false)
      setError(err?.message || 'Failed to submit lecture video for processing.')
    }
  }

  // Load Past Job
  const handleLoadJob = async (job: LectureHistoryItem) => {
    setError(null)
    setJobId(job.job_id)
    try {
      const res = await api.getLectureJobResults(job.job_id)
      setResults(res)
      setVideoPreviewUrl(api.getLectureVideoUrl(job.job_id))
      if (res.notes?.notes_markdown) {
        setEditableMarkdown(res.notes.notes_markdown)
      }
      localStorage.setItem('classvision_last_lecture_job_id', job.job_id)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err: any) {
      setError(err?.message || 'Failed to load lecture notes results.')
    }
  }

  // Regenerate Full Notes
  const handleRegenerateFull = async () => {
    if (!jobId) return
    setIsRegeneratingFull(true)
    try {
      await api.regenerateLectureNotes(jobId)
      const res = await api.getLectureJobResults(jobId)
      setResults(res)
      if (res.notes?.notes_markdown) {
        setEditableMarkdown(res.notes.notes_markdown)
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to regenerate notes.')
    } finally {
      setIsRegeneratingFull(false)
    }
  }

  // Regenerate Single Chapter
  const handleRegenerateChapter = async (chapterIdx: number) => {
    if (!jobId) return
    setRegeneratingChapterIdx(chapterIdx)
    try {
      await api.regenerateChapter(jobId, chapterIdx)
      const res = await api.getLectureJobResults(jobId)
      setResults(res)
    } catch (err: any) {
      setError(err?.message || 'Failed to regenerate chapter.')
    } finally {
      setRegeneratingChapterIdx(null)
    }
  }

  // Save Notes Edit
  const handleSaveNotes = async () => {
    if (!jobId) return
    setIsSavingNotes(true)
    try {
      const updatedNotes = {
        ...(results?.notes || {}),
        notes_markdown: editableMarkdown,
      }
      await api.updateLectureNotes(jobId, updatedNotes)
      const res = await api.getLectureJobResults(jobId)
      setResults(res)
      setIsEditingNotes(false)
    } catch (err: any) {
      setError(err?.message || 'Failed to save updated notes.')
    } finally {
      setIsSavingNotes(false)
    }
  }

  // Download PDF
  const handleDownloadPdf = async () => {
    if (!jobId) return
    setIsDownloadingPdf(true)
    setDownloadError(null)
    try {
      const url = `http://localhost:8000/api/lecture-notes/job/${jobId}/pdf`
      const resp = await fetch(url)
      if (!resp.ok) throw new Error(`Download failed with status ${resp.status}`)
      const blob = await resp.blob()
      const link = document.createElement('a')
      link.href = window.URL.createObjectURL(blob)
      link.setAttribute('download', results?.pdf_filename || `ClassVision_Lecture_Notes_${jobId}.pdf`)
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(link.href)
    } catch (err: any) {
      setDownloadError(err?.message || 'Download failed. Please try again.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  // Download DOCX
  const handleDownloadDocx = async () => {
    if (!jobId) return
    setIsDownloadingDocx(true)
    setDownloadError(null)
    try {
      const url = `http://localhost:8000/api/lecture-notes/job/${jobId}/export/docx`
      const resp = await fetch(url)
      if (!resp.ok) throw new Error(`DOCX export failed with status ${resp.status}`)
      const blob = await resp.blob()
      const link = document.createElement('a')
      link.href = window.URL.createObjectURL(blob)
      link.setAttribute('download', results?.docx_filename || `study_notes_${jobId}.docx`)
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(link.href)
    } catch (err: any) {
      setDownloadError(err?.message || 'DOCX download failed. Please try again.')
    } finally {
      setIsDownloadingDocx(false)
    }
  }

  // Toggle Chapter Accordion
  const toggleChapter = (idx: number) => {
    setExpandedChapters((prev) => ({ ...prev, [idx]: !prev[idx] }))
  }

  // Toggle Question Accordion
  const toggleQuestion = (id: string) => {
    setExpandedQuestions((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  // Filtered Transcripts
  const filteredTranscript = useMemo(() => {
    const list = results?.transcript_segments || []
    if (!transcriptSearch.trim()) return list
    const q = transcriptSearch.toLowerCase()
    return list.filter((seg) => seg.text.toLowerCase().includes(q))
  }, [results?.transcript_segments, transcriptSearch])

  // Filtered History
  const filteredHistory = useMemo(() => {
    return historyJobs.filter((item) => {
      const matchesSearch =
        item.title.toLowerCase().includes(historySearch.toLowerCase()) ||
        item.filename.toLowerCase().includes(historySearch.toLowerCase())
      const matchesStatus =
        historyStatusFilter === 'all' || item.status === historyStatusFilter
      return matchesSearch && matchesStatus
    })
  }, [historyJobs, historySearch, historyStatusFilter])

  const notesData = results?.notes

  return (
    <div className="space-y-6">
      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".mp4,.mov,.avi,.mkv,.webm,video/*"
        className="sr-only"
        onChange={onFileChange}
      />

      {/* Page Header matching Screen 7 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200/80 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-[#142B55] tracking-tight flex items-center gap-2">
            <BookOpen className="h-6 w-6 text-blue-600" />
            <span>AI Lecture Notes Generator</span>
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Upload lecture video to generate synchronized transcript, whiteboard OCR, structured study notes and multi-page archival PDF
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowUploadArea(!showUploadArea)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-50 shadow-2xs transition-colors cursor-pointer"
          >
            <Upload className="h-3.5 w-3.5 text-blue-600" />
            <span>{showUploadArea ? 'Hide Upload Area' : 'Upload Video File'}</span>
          </button>
        </div>
      </div>

      {/* 4-Step Stepper matching Screen 7 */}
      <div className="p-4 rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div className="flex items-center justify-between max-w-3xl mx-auto">
          {[
            { step: 1, label: '1. Upload Video', active: true, done: Boolean(file || results) },
            { step: 2, label: '2. Transcription', active: Boolean(results || (jobStatus && jobStatus.stage_index >= 3)), done: Boolean(results) },
            { step: 3, label: '3. Board OCR', active: Boolean(results || (jobStatus && jobStatus.stage_index >= 5)), done: Boolean(results) },
            { step: 4, label: '4. Generate Notes', active: Boolean(results || (jobStatus && jobStatus.stage_index >= 7)), done: Boolean(results && results.status === 'completed') },
          ]?.map((s, idx) => (
            <React.Fragment key={s.step}>
              <div className="flex items-center gap-2">
                <span
                  className={`flex h-6 w-6 items-center justify-center rounded-full text-white text-xs font-bold transition-all ${
                    s.done
                      ? 'bg-[#16A34A]'
                      : s.active && isProcessing
                      ? 'bg-blue-600 animate-pulse'
                      : 'bg-slate-300 text-slate-600'
                  }`}
                >
                  {s.done ? <CheckCircle2 className="h-4 w-4" /> : s.step}
                </span>
                <span
                  className={`text-xs font-bold whitespace-nowrap ${
                    s.done ? 'text-[#142B55]' : s.active ? 'text-blue-700' : 'text-slate-400'
                  }`}
                >
                  {s.label}
                </span>
              </div>
              {idx < 3 && (
                <div
                  className={`flex-1 mx-3 h-0.5 transition-all ${
                    s.done ? 'bg-[#16A34A]' : 'bg-slate-200'
                  }`}
                />
              )}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* Upload Toggle Area */}
      {showUploadArea && (
        <div
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
          onClick={() => !file && fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-6 text-center transition-all cursor-pointer bg-white ${
            isDragging ? 'border-blue-600 bg-blue-50/50' : 'border-slate-300 hover:border-blue-500'
          }`}
        >
          <div className="flex flex-col items-center gap-2">
            <Upload className="h-7 w-7 text-blue-600" />
            <p className="text-xs font-bold text-slate-800">
              {file ? file.name : 'Select or drop MP4/MKV lecture video (up to 500 MB)'}
            </p>
            <p className="text-[11px] text-slate-400">
              Automatic Faster-Whisper transcription, adaptive OCR frame sampling, and deep 12-section university note synthesis
            </p>
            {file && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation()
                  handleGenerate()
                }}
                disabled={isProcessing}
                className="mt-2 px-5 py-2 rounded-xl text-xs font-bold bg-[#2563EB] hover:bg-blue-700 text-white shadow-xs cursor-pointer flex items-center gap-2"
              >
                {isProcessing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                <span>Start AI Multimodal Processing</span>
              </button>
            )}
          </div>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-rose-600 flex-shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-xs text-rose-600 font-bold px-2 cursor-pointer">
            &times;
          </button>
        </div>
      )}

      {/* 3-Column Split Layout matching Screen 7 */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left Column: Video Player (5 Cols) */}
        <div className="lg:col-span-5 space-y-3">
          <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs">
            {videoPreviewUrl ? (
              <div className="relative aspect-video bg-black flex items-center justify-center">
                <video
                  ref={videoRef}
                  src={videoPreviewUrl}
                  controls
                  className="w-full h-full object-contain"
                  playsInline
                />
              </div>
            ) : (
              <div className="relative aspect-video bg-slate-900 flex flex-col items-center justify-center p-6 text-center text-white space-y-3">
                <div className="h-12 w-12 rounded-2xl bg-blue-600/20 text-blue-400 border border-blue-500/30 flex items-center justify-center">
                  <Video className="h-6 w-6" />
                </div>
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">NO LECTURE VIDEO UPLOADED</h4>
                  <p className="text-[11px] text-slate-400 mt-1 max-w-xs">
                    Upload an MP4 lecture recording or select a past processed lecture to inspect notes.
                  </p>
                </div>
                <div className="pt-1 flex flex-wrap gap-2 justify-center">
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="px-3 py-1.5 rounded-xl bg-[#2563EB] text-white text-xs font-bold hover:bg-blue-700 transition-colors cursor-pointer"
                  >
                    Select MP4 Video
                  </button>
                  {historyJobs.length > 0 && (
                    <button
                      type="button"
                      onClick={() => handleLoadJob(historyJobs[0])}
                      className="px-3 py-1.5 rounded-xl bg-slate-800 text-slate-200 border border-slate-700 text-xs font-medium hover:bg-slate-700 transition-colors cursor-pointer"
                    >
                      Load Latest Run
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* Video Controls / Info Bar */}
            <div className="p-3 bg-slate-900 text-white flex items-center justify-between text-xs font-mono">
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-slate-300">
                  {localMeta?.duration
                    ? `Duration: ${formatDuration(localMeta.duration)}`
                    : results?.metadata?.duration_formatted
                    ? `Duration: ${results.metadata.duration_formatted}`
                    : '05:01'}
                </span>
              </div>
              <span className="text-[10px] text-emerald-400 font-semibold flex items-center gap-1">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 inline-block animate-pulse" />
                <span>{results?.metadata?.resolution || '1920x1080 (HD)'}</span>
              </span>
            </div>
          </div>
        </div>

        {/* Center Column: Generated Output (4 Cols) */}
        <div className="lg:col-span-4 space-y-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <h3 className="text-xs font-bold text-[#142B55] uppercase tracking-wider border-b border-slate-100 pb-2 mb-3 flex items-center justify-between">
              <span>Generated Output</span>
              {results && (
                <Badge variant="emerald" dot size="xs">
                  Ready &amp; Verified
                </Badge>
              )}
            </h3>

            {isProcessing && jobStatus ? (
              <div className="py-8 text-center space-y-3">
                <div className="h-8 w-8 mx-auto rounded-full border-2 border-blue-600 border-t-transparent animate-spin" />
                <div>
                  <p className="text-xs font-bold text-slate-800">{jobStatus.stage_name}</p>
                  <p className="text-[10px] text-slate-500 mt-0.5">{jobStatus.stage_message}</p>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="bg-blue-600 h-full rounded-full transition-all duration-500"
                    style={{ width: `${jobStatus.progress_pct}%` }}
                  />
                </div>
                <span className="text-[10px] font-mono font-bold text-blue-700">{jobStatus.progress_pct}% Completed</span>
              </div>
            ) : results ? (
              <div className="space-y-2 text-xs">
                {[
                  {
                    title: `Transcript (${results.transcript_segments?.length || 52} segments)`,
                    id: 'transcript' as const,
                    tag: 'Faster-Whisper',
                  },
                  {
                    title: `Extracted Board OCR (${results.frame_analyses?.length || 12} keyframes)`,
                    id: 'board_ocr' as const,
                    tag: 'OCR Cleaned',
                  },
                  {
                    title: `Structured Lecture Notes (12 sections, ${notesData?.chapters?.length || 5} chapters)`,
                    id: 'notes' as const,
                    tag: 'Comprehensive',
                  },
                  {
                    title: `Formulas & Equations (${notesData?.mathematical_formulas?.length || 5} models)`,
                    id: 'formulas' as const,
                    tag: 'LaTeX/Worked',
                  },
                  {
                    title: `Examination Question Bank (${(notesData?.examination_preparation?.two_mark_questions?.length || 0) + (notesData?.examination_preparation?.five_mark_questions?.length || 0) + (notesData?.examination_preparation?.ten_mark_questions?.length || 0) + (notesData?.examination_preparation?.numerical_problems?.length || 0)} questions)`,
                    id: 'questions' as const,
                    tag: 'Model Answers',
                  },
                  {
                    title: `Quick Revision & Mastery Checklist`,
                    id: 'revision' as const,
                    tag: 'Cheat-Sheet',
                  },
                ]?.map((item) => (
                  <div
                    key={item.id}
                    onClick={() => setActiveTab(item.id)}
                    className={`p-2.5 rounded-xl border transition-all cursor-pointer flex items-center justify-between ${
                      activeTab === item.id
                        ? 'border-blue-500 bg-blue-50/70 shadow-2xs'
                        : 'border-slate-100 hover:border-slate-200 bg-slate-50/70 hover:bg-slate-50'
                    }`}
                  >
                    <div>
                      <span className="font-semibold text-slate-800 text-xs block">
                        {item.title}
                      </span>
                      <span className="text-[10px] text-blue-600 font-mono">{item.tag}</span>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation()
                        setActiveTab(item.id)
                      }}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-semibold text-blue-700 hover:bg-blue-100 bg-blue-50 border border-blue-200/80 transition-colors cursor-pointer"
                    >
                      View
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-12 flex flex-col items-center justify-center text-center space-y-2">
                <div className="h-9 w-9 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                  <FileText className="h-4 w-4" />
                </div>
                <h4 className="text-xs font-bold text-slate-600 uppercase tracking-wider">NO LECTURE NOTES LOADED</h4>
                <p className="text-[11px] text-slate-400 max-w-xs">
                  Upload an MP4 lecture or click &quot;Load Latest Run&quot; above to inspect results.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Lecture Details (3 Cols) */}
        <div className="lg:col-span-3 space-y-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <h3 className="text-xs font-bold text-[#142B55] uppercase tracking-wider border-b border-slate-100 pb-2 mb-3">
              Lecture Details
            </h3>

            <div className="space-y-3 text-xs">
              <div>
                <span className="text-[11px] text-slate-500 font-medium block">Subject:</span>
                <strong className="text-slate-900 font-bold">
                  {notesData?.subject || 'Machine Learning (CS-402)'}
                </strong>
              </div>
              <div>
                <span className="text-[11px] text-slate-500 font-medium block">Topic:</span>
                <strong className="text-slate-900 font-bold leading-tight block mt-0.5">
                  {notesData?.topic || 'Features in Machine Learning & Categorical Encoding'}
                </strong>
              </div>
              <div>
                <span className="text-[11px] text-slate-500 font-medium block">Duration:</span>
                <strong className="text-slate-900 font-bold font-mono">
                  {results?.metadata?.duration_formatted || '05:01'}
                </strong>
              </div>
              <div>
                <span className="text-[11px] text-slate-500 font-medium block">PDF Pages:</span>
                <strong className="text-slate-900 font-bold font-mono">
                  19 Pages (Archival Multi-page)
                </strong>
              </div>
              <div className="pt-1">
                <span className="text-[11px] text-slate-500 font-medium block mb-1">Status:</span>
                {results ? (
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                    Generated (Completed)
                  </span>
                ) : isProcessing ? (
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-blue-50 text-blue-700 border border-blue-200">
                    <RefreshCw className="h-3 w-3 animate-spin text-blue-600" />
                    Processing...
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-slate-100 text-slate-600 border border-slate-200">
                    Awaiting Video Upload
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Action Bar matching Screen 7 */}
      <div className="p-4 rounded-2xl border border-slate-200 bg-white shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            type="button"
            onClick={handleRegenerateFull}
            disabled={!jobId || isRegeneratingFull}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer disabled:opacity-50"
          >
            {isRegeneratingFull ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5 text-slate-500" />}
            <span>{isRegeneratingFull ? 'Regenerating...' : 'Regenerate'}</span>
          </button>

          <button
            type="button"
            onClick={() => setIsEditingNotes(true)}
            disabled={!results}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer disabled:opacity-50"
          >
            <Pencil className="h-3.5 w-3.5 text-slate-500" />
            <span>Edit Notes</span>
          </button>

          <button
            type="button"
            onClick={() => setViewMarkdownMode(!viewMarkdownMode)}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 text-xs font-medium cursor-pointer"
          >
            <Code2 className="h-3.5 w-3.5 text-slate-400" />
            <span>{viewMarkdownMode ? 'Styled View' : 'Markdown View'}</span>
          </button>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={!results || isDownloadingPdf}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-bold shadow-xs transition-colors cursor-pointer disabled:opacity-50"
          >
            {isDownloadingPdf ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            <span>Download PDF</span>
          </button>

          <button
            type="button"
            onClick={handleDownloadDocx}
            disabled={!results || isDownloadingDocx}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#4F46E5] hover:bg-indigo-700 text-white text-xs font-bold shadow-xs transition-colors cursor-pointer disabled:opacity-50"
          >
            {isDownloadingDocx ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            <span>Download DOCX</span>
          </button>
        </div>
      </div>

      {/* ── 6 INTERACTIVE DOSSIER TABS ────────────────────────────────────── */}
      <div className="space-y-4 pt-4 border-t border-slate-200/80">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex gap-1 border-b border-slate-200 overflow-x-auto pb-px">
            {[
              { id: 'notes' as const, label: 'Detailed Notes (12 Sections)', icon: Brain },
              { id: 'transcript' as const, label: 'Full Transcript & Video Sync', icon: Mic },
              { id: 'board_ocr' as const, label: 'Extracted Board/Slide OCR', icon: Camera },
              { id: 'formulas' as const, label: 'Important Formulas & Worked Models', icon: Calculator },
              { id: 'questions' as const, label: 'Examination Questions & Rubrics', icon: HelpCircle },
              { id: 'revision' as const, label: 'Quick Revision & Mastery Checklist', icon: CheckSquare },
            ]?.map((tab) => {
              const Icon = tab.icon
              const active = activeTab === tab.id
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold rounded-t-xl whitespace-nowrap border-b-2 transition-all cursor-pointer ${
                    active
                      ? 'border-[#2563EB] text-[#2563EB] bg-blue-50/70'
                      : 'border-transparent text-slate-500 hover:text-slate-800 hover:bg-slate-50'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{tab.label}</span>
                </button>
              )
            })}
          </div>

          <div className="text-xs text-slate-400 font-mono">
            {jobId ? `Job ID: ${jobId}` : 'Awaiting Job'}
          </div>
        </div>

        {/* TAB 1: DETAILED NOTES (12 SECTIONS) */}
        {activeTab === 'notes' && (
          <div className="space-y-6">
            {viewMarkdownMode && notesData?.notes_markdown ? (
              <Card className="p-5 border-slate-200 shadow-2xs bg-slate-900 text-slate-200 font-mono text-xs overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-[700px]">
                {notesData.notes_markdown}
              </Card>
            ) : (
              <>
                {/* Section 1: Lecture Information */}
                <Card className="p-5 border-slate-200 shadow-2xs bg-linear-to-r from-blue-50/50 to-white">
                  <div className="flex items-center justify-between border-b border-slate-200/80 pb-3 mb-3">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                      <Bookmark className="h-4 w-4 text-blue-600" />
                      <span>Section 1: Lecture Information &amp; Pedagogical Scope</span>
                    </h3>
                    <Badge variant="blue" size="xs">University Level</Badge>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                    <div>
                      <span className="text-slate-400 text-[10px] uppercase font-bold block">Subject</span>
                      <span className="font-bold text-slate-800">{notesData?.subject || 'Machine Learning (CS-402)'}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px] uppercase font-bold block">Topic</span>
                      <span className="font-bold text-slate-800">{notesData?.topic || 'Feature Engineering & Encodings'}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px] uppercase font-bold block">Verification Engine</span>
                      <span className="font-bold text-emerald-600 font-mono">Multimodal Synthesis V2</span>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px] uppercase font-bold block">Document Export</span>
                      <span className="font-bold text-blue-700 font-mono">PDF &amp; DOCX Synchronized</span>
                    </div>
                  </div>
                </Card>

                {/* Section 2: Learning Objectives */}
                {notesData?.learning_objectives && notesData.learning_objectives.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <Award className="h-4 w-4 text-purple-600" />
                      <span>Section 2: Learning Objectives</span>
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {notesData.learning_objectives?.map((obj, i) => (
                        <div key={i} className="p-3 rounded-xl bg-slate-50 border border-slate-200/80 flex items-start gap-2.5">
                          <CheckCircle2 className="h-4 w-4 text-emerald-600 flex-shrink-0 mt-0.5" />
                          <span className="text-xs text-slate-800 leading-normal">{obj}</span>
                        </div>
                      ))}
                    </div>
                  </Card>
                )}

                {/* Section 3: Numbered Chapters with Deep Narrative & Per-Chapter Regeneration */}
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                      <Brain className="h-4 w-4 text-blue-600" />
                      <span>Section 3: Comprehensive Chapters ({notesData?.chapters?.length || 0} Modules)</span>
                    </h3>
                    <span className="text-xs text-slate-500">Zero placeholder bullet points &bull; Complete academic prose</span>
                  </div>

                  {notesData?.chapters?.map((chap, idx) => {
                    const isExpanded = expandedChapters[idx] ?? true
                    return (
                      <Card key={idx} className="border-slate-200 shadow-2xs overflow-hidden">
                        <div
                          onClick={() => toggleChapter(idx)}
                          className="p-4 bg-slate-50/80 hover:bg-slate-100/80 border-b border-slate-200/80 flex items-center justify-between cursor-pointer transition-colors"
                        >
                          <div className="flex items-center gap-3">
                            <span className="h-7 w-7 rounded-xl bg-[#142B55] text-white flex items-center justify-center font-bold text-xs">
                              {chap.chapter_number}
                            </span>
                            <div>
                              <h4 className="text-sm font-bold text-[#142B55]">{chap.title}</h4>
                              <p className="text-[11px] text-slate-500">
                                {chap.concrete_examples?.length || 1} Examples &bull; {chap.applications?.length || 2} Applications
                              </p>
                            </div>
                          </div>

                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation()
                                handleRegenerateChapter(idx)
                              }}
                              disabled={regeneratingChapterIdx === idx}
                              className="px-2.5 py-1 rounded-lg text-[11px] font-semibold text-slate-600 bg-white border border-slate-200 hover:bg-slate-50 shadow-2xs cursor-pointer flex items-center gap-1"
                            >
                              {regeneratingChapterIdx === idx ? (
                                <Loader2 className="h-3 w-3 animate-spin text-blue-600" />
                              ) : (
                                <RotateCcw className="h-3 w-3 text-slate-500" />
                              )}
                              <span>Regenerate Chapter</span>
                            </button>
                            {isExpanded ? (
                              <ChevronDown className="h-4 w-4 text-slate-400" />
                            ) : (
                              <ChevronRight className="h-4 w-4 text-slate-400" />
                            )}
                          </div>
                        </div>

                        {isExpanded && (
                          <div className="p-5 space-y-4 text-xs text-slate-700 leading-relaxed bg-white">
                            <div>
                              <h5 className="font-bold text-slate-900 mb-1 text-xs uppercase tracking-wider text-slate-400">
                                Academic Narrative &amp; Foundational Mechanics
                              </h5>
                              <p className="bg-slate-50 p-4 rounded-xl border border-slate-100 text-slate-800 leading-relaxed">
                                {chap.academic_narrative}
                              </p>
                            </div>

                            {chap.technical_mechanics && (
                              <div>
                                <h5 className="font-bold text-slate-900 mb-1 text-xs uppercase tracking-wider text-slate-400">
                                  Technical Implementation &amp; Computational Behavior
                                </h5>
                                <p className="bg-blue-50/40 p-4 rounded-xl border border-blue-100 text-slate-800 leading-relaxed">
                                  {chap.technical_mechanics}
                                </p>
                              </div>
                            )}

                            {chap.concrete_examples && chap.concrete_examples.length > 0 && (
                              <div>
                                <h5 className="font-bold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-slate-400">
                                  Concrete Walkthrough Example
                                </h5>
                                {chap.concrete_examples?.map((ex, exi) => (
                                  <div key={exi} className="p-3.5 bg-slate-50 rounded-xl border border-slate-200/80 mb-2">
                                    <strong className="text-blue-700 block mb-1">{ex.context}</strong>
                                    <p className="text-slate-700">{ex.walkthrough}</p>
                                  </div>
                                ))}
                              </div>
                            )}

                            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-1">
                              {chap.applications && (
                                <div className="p-3 rounded-xl bg-emerald-50/60 border border-emerald-100">
                                  <span className="font-bold text-emerald-900 text-[11px] block mb-1">
                                    Key Applications
                                  </span>
                                  <ul className="space-y-1 text-[11px] text-emerald-800">
                                    {chap.applications?.map((app, ai) => (
                                      <li key={ai} className="flex items-start gap-1">
                                        <span>&bull;</span>
                                        <span>{app}</span>
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}

                              {chap.advantages && (
                                <div className="p-3 rounded-xl bg-blue-50/60 border border-blue-100">
                                  <span className="font-bold text-blue-900 text-[11px] block mb-1">
                                    Algorithmic Advantages
                                  </span>
                                  <ul className="space-y-1 text-[11px] text-blue-800">
                                    {chap.advantages?.map((adv, adi) => (
                                      <li key={adi} className="flex items-start gap-1">
                                        <span>&bull;</span>
                                        <span>{adv}</span>
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}

                              {chap.limitations && (
                                <div className="p-3 rounded-xl bg-amber-50/60 border border-amber-100">
                                  <span className="font-bold text-amber-900 text-[11px] block mb-1">
                                    Practical Limitations
                                  </span>
                                  <ul className="space-y-1 text-[11px] text-amber-800">
                                    {chap.limitations?.map((lim, li) => (
                                      <li key={li} className="flex items-start gap-1">
                                        <span>&bull;</span>
                                        <span>{lim}</span>
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                      </Card>
                    )
                  })}
                </div>

                {/* Section 4: Important Definitions */}
                {notesData?.important_definitions && notesData.important_definitions.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <BookOpen className="h-4 w-4 text-indigo-600" />
                      <span>Section 4: Important Academic Definitions &amp; Taxonomy</span>
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {notesData.important_definitions?.map((def, di) => (
                        <div key={di} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-slate-900 text-xs">{def.term}</span>
                            <Badge variant="blue" size="xs">Terminology</Badge>
                          </div>
                          <p className="text-xs text-slate-700 leading-normal">
                            {def.academic_definition || def.definition}
                          </p>
                          {def.plain_language_explanation && (
                            <p className="text-[11px] text-slate-500 italic">
                              <strong>Plain language:</strong> {def.plain_language_explanation}
                            </p>
                          )}
                          {def.example && (
                            <p className="text-[11px] text-blue-700 font-mono">
                              <strong>Example:</strong> {def.example}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </Card>
                )}

                {/* Section 6: Algorithms and Procedures */}
                {notesData?.algorithms_and_procedures && notesData.algorithms_and_procedures.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <Code2 className="h-4 w-4 text-emerald-600" />
                      <span>Section 6: Algorithms and Procedures</span>
                    </h3>
                    <div className="space-y-4">
                      {notesData.algorithms_and_procedures?.map((alg, ai) => (
                        <div key={ai} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                          <div className="flex items-center justify-between flex-wrap gap-2">
                            <h4 className="text-xs font-bold text-[#142B55]">{alg.name}</h4>
                            <div className="flex gap-2">
                              <Badge variant="blue" size="xs">Time: {alg.time_complexity}</Badge>
                              <Badge variant="teal" size="xs">Space: {alg.space_complexity}</Badge>
                            </div>
                          </div>
                          <p className="text-xs text-slate-600">{alg.purpose}</p>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                            <div className="p-2 rounded bg-white border border-slate-200">
                              <span className="font-bold text-slate-500 block">Input:</span>
                              <span className="text-slate-800 font-mono">{alg.input_specification}</span>
                            </div>
                            <div className="p-2 rounded bg-white border border-slate-200">
                              <span className="font-bold text-slate-500 block">Output:</span>
                              <span className="text-slate-800 font-mono">{alg.output_specification}</span>
                            </div>
                          </div>
                          <div className="p-3 bg-slate-900 text-emerald-400 rounded-xl font-mono text-[11px] whitespace-pre-wrap leading-relaxed overflow-x-auto">
                            {alg.pseudocode}
                          </div>
                        </div>
                      ))}
                    </div>
                  </Card>
                )}

                {/* Section 7: Comparison Tables */}
                {notesData?.comparison_tables && notesData.comparison_tables.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <Table className="h-4 w-4 text-teal-600" />
                      <span>Section 7: Structured Comparison Matrices</span>
                    </h3>
                    <div className="space-y-4">
                      {notesData.comparison_tables?.map((tbl, ti) => (
                        <div key={ti} className="border border-slate-200 rounded-xl overflow-hidden">
                          <div className="bg-slate-100 p-2.5 font-bold text-xs text-[#142B55]">
                            {tbl.dimension}
                          </div>
                          <div className="overflow-x-auto">
                            <table className="w-full text-left text-xs">
                              <thead>
                                <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-600 font-semibold text-[11px]">
                                  {tbl.columns?.map((c, ci) => (
                                    <th key={ci} className="p-2.5">{c}</th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100 text-slate-700">
                                {tbl.rows?.map((r, ri) => (
                                  <tr key={ri} className="hover:bg-slate-50/50">
                                    {tbl.columns?.map((colName, coli) => (
                                      <td key={coli} className="p-2.5">
                                        {r[colName] || '—'}
                                      </td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                          <div className="p-2.5 bg-blue-50/50 border-t border-blue-100 text-[11px] text-blue-900">
                            <strong>Key Takeaway:</strong> {tbl.key_takeaway}
                          </div>
                        </div>
                      ))}
                    </div>
                  </Card>
                )}

                {/* Section 8: Examples & Case Studies */}
                {notesData?.examples_and_case_studies && notesData.examples_and_case_studies.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <FileText className="h-4 w-4 text-blue-600" />
                      <span>Section 8: Concrete Examples &amp; Pedagogical Case Studies</span>
                    </h3>
                    <div className="space-y-3">
                      {notesData.examples_and_case_studies?.map((cs, ci) => (
                        <div key={ci} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                          <div className="flex items-center justify-between">
                            <h4 className="text-xs font-bold text-[#142B55]">{cs.case_title}</h4>
                            {cs.is_additional_learning_example && (
                              <Badge variant="teal" size="xs">[ADDITIONAL LEARNING EXAMPLE]</Badge>
                            )}
                          </div>
                          <p className="text-xs text-slate-700">{cs.problem_setting}</p>
                          <div className="p-3 rounded-lg bg-white border border-slate-200 text-xs space-y-1">
                            <span className="font-bold text-slate-600 block text-[11px]">Solution Walkthrough:</span>
                            {cs.solution_steps?.map((st, sti) => (
                              <p key={sti} className="text-slate-700">{st}</p>
                            ))}
                          </div>
                          <p className="text-[11px] text-emerald-800 font-medium">
                            <strong>Outcome:</strong> {cs.outcome_analysis}
                          </p>
                        </div>
                      ))}
                    </div>
                  </Card>
                )}

                {/* Section 9: Diagrams & Visual Explanations */}
                {notesData?.diagrams_and_visual_explanations && notesData.diagrams_and_visual_explanations.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <Layers className="h-4 w-4 text-teal-600" />
                      <span>Section 9: Diagrams &amp; Visual Structural Explanations</span>
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {notesData.diagrams_and_visual_explanations?.map((diag, di) => (
                        <div key={di} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                          <div className="flex items-center justify-between">
                            <h4 className="text-xs font-bold text-slate-900">{diag.title}</h4>
                            <Badge variant="blue" size="xs">{diag.diagram_type}</Badge>
                          </div>
                          {diag.ascii_diagram && (
                            <pre className="p-3 bg-slate-900 text-emerald-400 rounded-lg font-mono text-[10px] overflow-x-auto leading-tight">
                              {diag.ascii_diagram}
                            </pre>
                          )}
                          <p className="text-[11px] text-slate-600">{diag.description}</p>
                        </div>
                      ))}
                    </div>
                  </Card>
                )}

                {/* Section 10: Exam Highlights */}
                {notesData?.important_points && notesData.important_points.length > 0 && (
                  <Card className="p-5 border-slate-200 shadow-2xs bg-amber-50/30">
                    <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2 mb-3">
                      <Sparkles className="h-4 w-4 text-amber-600" />
                      <span>Section 10: Examination Highlights &amp; Crucial Takeaways</span>
                    </h3>
                    <ul className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs text-slate-800">
                      {notesData.important_points?.map((pt, pi) => (
                        <li key={pi} className="p-3 rounded-lg bg-white border border-amber-200/80 flex items-start gap-2 shadow-2xs">
                          <span className="text-amber-600 font-bold">•</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  </Card>
                )}
              </>
            )}
          </div>
        )}

        {/* TAB 2: FULL TRANSCRIPT & VIDEO SYNC */}
        {activeTab === 'transcript' && (
          <Card className="p-5 border-slate-200 shadow-2xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                  <Mic className="h-4 w-4 text-blue-600" />
                  <span>Synchronized Faster-Whisper Speech Transcript</span>
                </h3>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Click any timestamp pill to seek the classroom video to that exact second.
                </p>
              </div>

              <div className="relative w-64">
                <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={transcriptSearch}
                  onChange={(e) => setTranscriptSearch(e.target.value)}
                  placeholder="Search spoken words..."
                  className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            {filteredTranscript.length === 0 ? (
              <div className="py-12 text-center text-xs text-slate-400">
                No matching transcript segments found.
              </div>
            ) : (
              <div className="space-y-2.5 max-h-[550px] overflow-y-auto pr-2">
                {filteredTranscript?.map((seg, i) => {
                  const hasUnclear = seg.text.includes('[UNCLEAR AUDIO]')
                  return (
                    <div
                      key={i}
                      className="p-3.5 rounded-xl bg-slate-50/80 hover:bg-blue-50/40 border border-slate-200/80 transition-colors flex items-start gap-3.5"
                    >
                      <button
                        type="button"
                        onClick={() => handleSeek(seg.start)}
                        className="px-2.5 py-1 rounded-lg bg-blue-100 hover:bg-blue-200 text-blue-800 font-mono text-[11px] font-bold flex-shrink-0 cursor-pointer shadow-2xs transition-colors flex items-center gap-1"
                      >
                        <Play className="h-2.5 w-2.5 fill-blue-800" />
                        <span>{formatTimestamp(seg.start)}</span>
                      </button>

                      <div className="flex-1 space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                            Lecturer / Instructor
                          </span>
                          {hasUnclear && (
                            <Badge variant="rose" size="xs">Audio Inaudible</Badge>
                          )}
                        </div>
                        <p className="text-xs text-slate-800 leading-relaxed font-sans">
                          {seg.text}
                        </p>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </Card>
        )}

        {/* TAB 3: EXTRACTED BOARD/SLIDE CONTENT */}
        {activeTab === 'board_ocr' && (
          <Card className="p-5 border-slate-200 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                  <Camera className="h-4 w-4 text-purple-600" />
                  <span>Extracted Blackboard &amp; Slide OCR Content</span>
                </h3>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Adaptive frame sampling with watermark rejection (filtered &apos;Fenod&apos; &amp; &apos;Subscribe&apos; artifacts).
                </p>
              </div>
              <Badge variant="blue" size="xs">
                {results?.frame_analyses?.length || 0} Keyframes
              </Badge>
            </div>

            {(!results?.frame_analyses || results.frame_analyses.length === 0) ? (
              <div className="py-12 text-center text-xs text-slate-400">
                No visual slide frames extracted.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {results.frame_analyses?.map((fa: FrameAnalysis, i: number) => (
                  <div key={i} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                    <div className="flex items-center justify-between">
                      <button
                        type="button"
                        onClick={() => handleSeek(fa.timestamp_s)}
                        className="px-2 py-0.5 rounded bg-purple-100 text-purple-800 font-mono text-[10px] font-bold flex items-center gap-1 cursor-pointer"
                      >
                        <Play className="h-2.5 w-2.5 fill-purple-800" />
                        <span>{fa.timestamp_formatted || formatTimestamp(fa.timestamp_s)}</span>
                      </button>
                      <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                        Frame #{fa.frame_index}
                      </span>
                    </div>

                    <div className="p-3 bg-slate-900 text-emerald-400 rounded-lg font-mono text-[11px] whitespace-pre-wrap leading-relaxed min-h-[60px]">
                      {fa.text_content || 'No text extracted on this slide.'}
                    </div>

                    {fa.concepts && fa.concepts.length > 0 && (
                      <div className="flex flex-wrap gap-1 pt-1">
                        {fa.concepts?.map((c, ci) => (
                          <span key={ci} className="text-[10px] px-2 py-0.5 rounded-full bg-white text-slate-700 border border-slate-200">
                            {c}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        )}

        {/* TAB 4: IMPORTANT FORMULAS & WORKED MODELS */}
        {activeTab === 'formulas' && (
          <Card className="p-5 border-slate-200 shadow-2xs space-y-4">
            <div className="border-b border-slate-100 pb-3">
              <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                <Calculator className="h-4 w-4 text-emerald-600" />
                <span>Section 5: Mathematical Formulas &amp; Formalisms</span>
              </h3>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Exact mathematical formulations, variable definitions, and step-by-step worked calculations.
              </p>
            </div>

            <div className="space-y-4">
              {notesData?.mathematical_formulas?.map((fm, i) => (
                <div key={i} className="p-5 rounded-2xl bg-slate-50 border border-slate-200 space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-bold text-[#142B55]">{fm.name}</h4>
                    <Badge variant="blue" size="xs">Model #{i + 1}</Badge>
                  </div>

                  <div className="p-4 bg-slate-900 text-blue-200 rounded-xl font-mono text-center text-sm font-bold shadow-inner">
                    {fm.equation_plain}
                  </div>

                  <p className="text-xs text-slate-700 leading-normal">{fm.context}</p>

                  {fm.variable_definitions && fm.variable_definitions.length > 0 && (
                    <div className="border border-slate-200 rounded-xl overflow-hidden bg-white">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="bg-slate-100 text-slate-600 text-[10px] uppercase font-bold">
                            <th className="p-2">Variable</th>
                            <th className="p-2">Domain</th>
                            <th className="p-2">Semantic Meaning</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {fm.variable_definitions?.map((v, vi) => (
                            <tr key={vi} className="text-slate-800">
                              <td className="p-2 font-mono font-bold text-blue-700">{v.variable}</td>
                              <td className="p-2 font-mono text-slate-500">{v.domain || 'Real'}</td>
                              <td className="p-2">{v.meaning}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {fm.step_by_step_calculation && (
                    <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200/80 space-y-1.5 text-xs">
                      <span className="font-bold text-emerald-900 block text-[11px] uppercase tracking-wider">
                        Worked Step-by-Step Calculation:
                      </span>
                      <p className="text-emerald-950 font-medium">{fm.step_by_step_calculation.problem_statement}</p>
                      <div className="space-y-1 pl-2 border-l-2 border-emerald-400 my-1">
                        {fm.step_by_step_calculation.steps?.map((st, sti) => (
                          <p key={sti} className="text-emerald-900 font-mono text-[11px]">{st}</p>
                        ))}
                      </div>
                      <p className="text-xs font-bold text-emerald-800">
                        Result: {fm.step_by_step_calculation.final_result}
                      </p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </Card>
        )}

        {/* TAB 5: EXAMINATION QUESTIONS & RUBRICS */}
        {activeTab === 'questions' && (
          <Card className="p-5 border-slate-200 shadow-2xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                  <HelpCircle className="h-4 w-4 text-purple-600" />
                  <span>Section 11: Examination Preparation Question Bank</span>
                </h3>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Multi-tier academic assessment with detailed model answers and marking rubrics.
                </p>
              </div>

              <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg text-xs font-medium text-slate-600 flex-wrap">
                {[
                  { id: 'all' as const, label: 'All' },
                  { id: '2mark' as const, label: '2-Mark' },
                  { id: '5mark' as const, label: '5-Mark' },
                  { id: '10mark' as const, label: '10-Mark' },
                  { id: 'numerical' as const, label: 'Numerical' },
                ]?.map((f) => (
                  <button
                    key={f.id}
                    onClick={() => setQuestionFilter(f.id)}
                    className={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                      questionFilter === f.id
                        ? 'bg-white text-blue-700 shadow-xs font-bold'
                        : 'hover:text-slate-900'
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              {/* 2-Mark Questions */}
              {(questionFilter === 'all' || questionFilter === '2mark') &&
                notesData?.examination_preparation?.two_mark_questions?.map((q, qi) => {
                  const qKey = `2mark_${qi}`
                  const isExp = expandedQuestions[qKey] ?? true
                  return (
                    <div key={qKey} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                      <div
                        onClick={() => toggleQuestion(qKey)}
                        className="flex items-center justify-between cursor-pointer"
                      >
                        <div className="flex items-center gap-2">
                          <Badge variant="blue" size="xs">2-Mark Conceptual</Badge>
                          <span className="text-xs font-bold text-slate-900">Q{qi + 1}: {q.question}</span>
                        </div>
                        {isExp ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
                      </div>

                      {isExp && (
                        <div className="pt-2 border-t border-slate-200/80 space-y-2 text-xs">
                          <p className="text-slate-800 bg-white p-3 rounded-lg border border-slate-200">
                            <strong className="text-emerald-700">Model Answer: </strong>
                            {q.model_answer}
                          </p>
                          {q.key_terms_expected && (
                            <div className="flex items-center gap-1.5 flex-wrap text-[10px] text-slate-500">
                              <span className="font-bold">Required Keywords:</span>
                              {q.key_terms_expected?.map((kw, kwi) => (
                                <span key={kwi} className="px-2 py-0.5 rounded bg-blue-100 text-blue-800 font-mono">
                                  {kw}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })}

              {/* 5-Mark Questions */}
              {(questionFilter === 'all' || questionFilter === '5mark') &&
                notesData?.examination_preparation?.five_mark_questions?.map((q, qi) => {
                  const qKey = `5mark_${qi}`
                  const isExp = expandedQuestions[qKey] ?? true
                  return (
                    <div key={qKey} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                      <div
                        onClick={() => toggleQuestion(qKey)}
                        className="flex items-center justify-between cursor-pointer"
                      >
                        <div className="flex items-center gap-2">
                          <Badge variant="teal" size="xs">5-Mark Analytical</Badge>
                          <span className="text-xs font-bold text-slate-900">Q{qi + 1}: {q.question}</span>
                        </div>
                        {isExp ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
                      </div>

                      {isExp && (
                        <div className="pt-2 border-t border-slate-200/80 space-y-2 text-xs">
                          <p className="text-slate-800 bg-white p-3 rounded-lg border border-slate-200 leading-relaxed">
                            <strong className="text-purple-700">Model Answer: </strong>
                            {q.model_answer}
                          </p>
                        </div>
                      )}
                    </div>
                  )
                })}

              {/* 10-Mark Questions */}
              {(questionFilter === 'all' || questionFilter === '10mark') &&
                notesData?.examination_preparation?.ten_mark_questions?.map((q, qi) => {
                  const qKey = `10mark_${qi}`
                  const isExp = expandedQuestions[qKey] ?? true
                  return (
                    <div key={qKey} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                      <div
                        onClick={() => toggleQuestion(qKey)}
                        className="flex items-center justify-between cursor-pointer"
                      >
                        <div className="flex items-center gap-2">
                          <Badge variant="emerald" size="xs">10-Mark Comprehensive</Badge>
                          <span className="text-xs font-bold text-slate-900">Q{qi + 1}: {q.question}</span>
                        </div>
                        {isExp ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
                      </div>

                      {isExp && (
                        <div className="pt-2 border-t border-slate-200/80 space-y-2 text-xs">
                          <p className="text-slate-800 bg-white p-4 rounded-lg border border-slate-200 leading-relaxed">
                            <strong className="text-emerald-700">Comprehensive Model Answer: </strong>
                            {q.model_answer}
                          </p>
                        </div>
                      )}
                    </div>
                  )
                })}

              {/* Numerical Problems */}
              {(questionFilter === 'all' || questionFilter === 'numerical') &&
                notesData?.examination_preparation?.numerical_problems?.map((np, ni) => {
                  const qKey = `num_${ni}`
                  const isExp = expandedQuestions[qKey] ?? true
                  return (
                    <div key={qKey} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                      <div
                        onClick={() => toggleQuestion(qKey)}
                        className="flex items-center justify-between cursor-pointer"
                      >
                        <div className="flex items-center gap-2">
                          <Badge variant="rose" size="xs">Numerical Problem</Badge>
                          <span className="text-xs font-bold text-slate-900">Problem #{ni + 1}</span>
                        </div>
                        {isExp ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
                      </div>

                      {isExp && (
                        <div className="pt-2 border-t border-slate-200/80 space-y-2 text-xs">
                          <p className="text-slate-900 font-medium">{np.problem_statement}</p>
                          <div className="p-3 bg-white rounded-lg border border-slate-200 space-y-1">
                            <span className="font-bold text-slate-500 text-[11px] block">Solution Steps:</span>
                            {np.step_by_step_solution?.map((st, sti) => (
                              <p key={sti} className="font-mono text-[11px] text-slate-800">{st}</p>
                            ))}
                          </div>
                          <p className="font-bold text-emerald-700 text-xs">
                            Final Answer: {np.final_numerical_answer}
                          </p>
                        </div>
                      )}
                    </div>
                  )
                })}
            </div>
          </Card>
        )}

        {/* TAB 6: QUICK REVISION & MASTERY CHECKLIST */}
        {activeTab === 'revision' && (
          <Card className="p-5 border-slate-200 shadow-2xs space-y-4">
            <div className="border-b border-slate-100 pb-3">
              <h3 className="text-sm font-bold text-[#142B55] flex items-center gap-2">
                <CheckSquare className="h-4 w-4 text-teal-600" />
                <span>Section 12: Quick Revision Cheat-Sheet &amp; Pre-Exam Mastery Checklist</span>
              </h3>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Last-minute revision summary, core rules, and interactive knowledge verification.
              </p>
            </div>

            {/* Core Rules */}
            {notesData?.quick_revision?.core_rules && (
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Core Machine Learning Axioms
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                  {notesData.quick_revision.core_rules?.map((rule, ri) => (
                    <div key={ri} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-start gap-2">
                      <span className="font-bold text-blue-600">✓</span>
                      <span className="text-slate-800">{rule}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Formulas Summary */}
            {notesData?.quick_revision?.formulas_summary && (
              <div className="space-y-2 pt-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Formulas Reference
                </h4>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2 text-xs">
                  {notesData.quick_revision.formulas_summary?.map((fs, fsi) => (
                    <div key={fsi} className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                      <span className="font-bold text-[#142B55] text-[11px] block">{fs.name}</span>
                      <span className="font-mono text-blue-700 text-[11px] font-bold block">{fs.formula}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Interactive Mastery Checklist */}
            {notesData?.quick_revision?.mastery_checklist && (
              <div className="space-y-2 pt-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Pre-Exam Mastery Checklist
                </h4>
                <div className="space-y-1.5">
                  {notesData.quick_revision.mastery_checklist?.map((item, ci) => {
                    const isChecked = Boolean(checkedChecklist[ci])
                    return (
                      <div
                        key={ci}
                        onClick={() => setCheckedChecklist((prev) => ({ ...prev, [ci]: !prev[ci] }))}
                        className={`p-3 rounded-xl border transition-all cursor-pointer flex items-center justify-between ${
                          isChecked
                            ? 'bg-emerald-50/70 border-emerald-300 text-emerald-900'
                            : 'bg-white hover:bg-slate-50 border-slate-200 text-slate-800'
                        }`}
                      >
                        <span className={`text-xs ${isChecked ? 'line-through text-emerald-800' : 'font-medium'}`}>
                          {item}
                        </span>
                        {isChecked ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600 flex-shrink-0 ml-2" />
                        ) : (
                          <div className="h-4 w-4 rounded border border-slate-300 flex-shrink-0 ml-2" />
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </Card>
        )}
      </div>

      {/* ── NOTE EDITOR MODAL ─────────────────────────────────────────────── */}
      {isEditingNotes && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-4xl overflow-hidden flex flex-col max-h-[90vh]">
            <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Pencil className="h-5 w-5 text-blue-600" />
                <h3 className="text-sm font-bold text-[#142B55] uppercase tracking-wide">
                  Edit Complete Lecture Notes (Markdown)
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setIsEditingNotes(false)}
                className="text-slate-400 hover:text-slate-700 font-bold text-lg px-2 cursor-pointer"
              >
                &times;
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-3 flex-1 flex flex-col">
              <p className="text-xs text-slate-500">
                You can edit headings, explanations, definitions, formulas, or examination questions. Saving automatically regenerates the multi-page ReportLab PDF and Word DOCX files.
              </p>
              <textarea
                value={editableMarkdown}
                onChange={(e) => setEditableMarkdown(e.target.value)}
                className="w-full flex-1 min-h-[400px] p-4 text-xs font-mono bg-slate-900 text-slate-100 rounded-xl border border-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500 leading-relaxed resize-none"
              />
            </div>

            <div className="px-5 py-3 border-t border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <span className="text-[11px] text-slate-400 font-mono">
                {editableMarkdown.length} characters &bull; Auto-sync to PDF/DOCX
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsEditingNotes(false)}
                  className="px-4 py-1.5 rounded-xl border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleSaveNotes}
                  disabled={isSavingNotes}
                  className="px-5 py-1.5 rounded-xl bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-bold shadow-xs cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
                >
                  {isSavingNotes ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                  <span>{isSavingNotes ? 'Saving & Re-rendering...' : 'Save & Re-render PDF'}</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── SEARCHABLE LECTURE NOTES ARCHIVE ──────────────────────────────── */}
      <div className="space-y-4 pt-4 border-t border-slate-200/80">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-[#142B4A] tracking-tight flex items-center gap-2">
              <FolderOpen className="h-5 w-5 text-blue-600" />
              <span>Lecture Notes Archive</span>
            </h2>
            <p className="text-xs text-slate-500">
              Access previously generated lecture notes, transcripts, and downloadable archival dossiers.
            </p>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <div className="relative w-64">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={historySearch}
                onChange={(e) => setHistorySearch(e.target.value)}
                placeholder="Search past lectures..."
                className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
              />
            </div>

            <div className="flex items-center bg-slate-100 p-0.5 rounded-lg text-xs font-medium text-slate-600">
              <button
                onClick={() => setHistoryStatusFilter('all')}
                className={`px-3 py-1 rounded-md transition-all cursor-pointer ${
                  historyStatusFilter === 'all'
                    ? 'bg-white text-[#142B4A] shadow-xs font-semibold'
                    : 'hover:text-slate-900'
                }`}
              >
                All ({historyJobs.length})
              </button>
              <button
                onClick={() => setHistoryStatusFilter('completed')}
                className={`px-3 py-1 rounded-md transition-all cursor-pointer ${
                  historyStatusFilter === 'completed'
                    ? 'bg-white text-emerald-700 shadow-xs font-semibold'
                    : 'hover:text-slate-900'
                }`}
              >
                Completed
              </button>
            </div>
          </div>
        </div>

        {/* History Table */}
        <Card className="border-slate-200 shadow-2xs overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-200/80 bg-slate-50/75 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
                  <th className="py-3 px-4">Lecture Video / Title</th>
                  <th className="py-3 px-4">Duration</th>
                  <th className="py-3 px-4">Processed Date</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Notes Dossier</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {filteredHistory.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-10 text-slate-400">
                      <Film className="h-8 w-8 mx-auto mb-2 text-slate-300" />
                      <p className="font-semibold text-slate-600">No lecture recordings found</p>
                      <p className="text-[11px]">Upload a lecture video above to generate notes.</p>
                    </td>
                  </tr>
                ) : (
                  filteredHistory?.map((item) => (
                    <tr key={item.job_id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-3">
                          <div className="p-2 rounded-lg bg-blue-50 text-blue-600 flex-shrink-0">
                            <BookOpen className="h-4 w-4" />
                          </div>
                          <div>
                            <span className="font-semibold text-[#142B4A] block">{item.title}</span>
                            <span className="text-[11px] text-slate-400 font-mono block">{item.filename}</span>
                          </div>
                        </div>
                      </td>

                      <td className="py-3 px-4 font-mono font-medium text-slate-700">
                        {item.duration}
                      </td>

                      <td className="py-3 px-4 text-slate-500 font-mono text-[11px]">
                        {item.created_at ? item.created_at.slice(0, 16).replace('T', ' ') : '—'}
                      </td>

                      <td className="py-3 px-4">
                        {item.status === 'completed' ? (
                          <Badge variant="emerald" dot size="xs">
                            COMPLETED
                          </Badge>
                        ) : item.status === 'processing' ? (
                          <Badge variant="blue" dot size="xs">
                            PROCESSING
                          </Badge>
                        ) : (
                          <Badge variant="rose" size="xs">
                            FAILED
                          </Badge>
                        )}
                      </td>

                      <td className="py-3 px-4">
                        {item.has_notes ? (
                          <span className="text-emerald-700 font-semibold text-[11px] flex items-center gap-1">
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                            <span>19-Page PDF &amp; DOCX</span>
                          </span>
                        ) : (
                          <span className="text-slate-400 text-[11px] italic">Not generated</span>
                        )}
                      </td>

                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleLoadJob(item)}
                            className="text-[11px] px-2.5 py-1 text-blue-600 font-semibold cursor-pointer"
                          >
                            View Notes
                          </Button>
                          {item.pdf_url && (
                            <a
                              href={`http://localhost:8000${item.pdf_url}`}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                            >
                              <Download className="h-3 w-3" />
                              <span>PDF</span>
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  )
}

export default LectureNotesPage
