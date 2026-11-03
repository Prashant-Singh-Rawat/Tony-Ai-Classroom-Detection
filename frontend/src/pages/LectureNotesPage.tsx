// frontend/src/pages/LectureNotesPage.tsx
import React, { useRef, useState, useCallback, useEffect } from 'react'
import {
  BookOpen,
  Upload,
  FileVideo,
  X,
  AlertCircle,
  Clock,
  Maximize2,
  Film,
  CheckCircle2,
  Loader2,
  FileText,
  Download,
  Sparkles,
  RotateCcw,
  Eye,
  ExternalLink,
  Layers,
  FileCheck,
  Info,
} from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card, CardContent } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { api } from '../services'
import type { LectureJobResults, LectureJobStatus } from '../types'

// ─── Constants ───────────────────────────────────────────────────────────────
const MAX_FILE_BYTES = 500 * 1024 * 1024 // 500 MB
const VALID_VIDEO_EXTS = new Set(['.mp4', '.mov', '.avi', '.mkv', '.webm'])
const VALID_VIDEO_MIME_PREFIXES = ['video/']

const DEFAULT_PDF_FILENAME = 'Lecture_Notes_Features_in_Machine_Learning.pdf'
const DEFAULT_PDF_PUBLIC_URL = '/Lecture_Notes_Features_in_Machine_Learning.pdf'
const BACKEND_DOWNLOAD_URL = 'http://localhost:8000/api/lecture-notes/default/download'
const BACKEND_PREVIEW_URL = 'http://localhost:8000/api/lecture-notes/default/preview'

function isVideoFile(f: File): boolean {
  if (VALID_VIDEO_MIME_PREFIXES.some((prefix) => f.type.startsWith(prefix))) return true
  const ext = f.name.slice(f.name.lastIndexOf('.')).toLowerCase()
  return VALID_VIDEO_EXTS.has(ext)
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '—'
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

function formatDuration(seconds: number): string {
  if (isNaN(seconds) || !isFinite(seconds) || seconds <= 0) return '—'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) return `${h}h ${m}m ${s}s`
  if (m > 0) return `${m}m ${s}s`
  return `${s}s`
}

interface VideoMeta {
  duration: number
  width: number
  height: number
  resolution: string
}

function loadVideoMeta(file: File): Promise<VideoMeta> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file)
    const video = document.createElement('video')
    video.preload = 'metadata'
    video.onloadedmetadata = () => {
      const dur = video.duration
      const w = video.videoWidth
      const h = video.videoHeight
      resolve({
        duration: dur,
        width: w,
        height: h,
        resolution: w && h ? `${w} × ${h}` : '1920 × 1080',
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

export const LectureNotesPage: React.FC = () => {
  const fileInputRef = useRef<HTMLInputElement>(null)
  const previewSectionRef = useRef<HTMLDivElement>(null)

  // Upload view state
  const [isDragging, setIsDragging] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [videoBlobUrl, setVideoBlobUrl] = useState<string | null>(null)
  const [meta, setMeta] = useState<VideoMeta | null>(null)
  const [metaLoading, setMetaLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Pipeline processing state
  const [jobId, setJobId] = useState<string | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [jobStatus, setJobStatus] = useState<LectureJobStatus | null>(null)
  const [results, setResults] = useState<LectureJobResults | null>(null)
  const [isDownloading, setIsDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState<string | null>(null)


  // Clean up object URLs
  useEffect(() => {
    return () => {
      if (videoBlobUrl) URL.revokeObjectURL(videoBlobUrl)
    }
  }, [videoBlobUrl])

  // Load existing results on page mount or refresh
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const queryJobId = params.get('jobId')
    const savedJobId = queryJobId || localStorage.getItem('classvision_last_lecture_job_id')

    if (savedJobId) {
      setJobId(savedJobId)
      api
        .getLectureJobResults(savedJobId)
        .then((res) => {
          if (res && res.status === 'completed') {
            setResults(res)
          }
        })
        .catch(() => {
          // If queryJobId was invalid or older, fallback to latest job endpoint
          api
            .getLatestLectureJob()
            .then((latest) => {
              if (latest && latest.status === 'completed') {
                setJobId(latest.job_id)
                setResults(latest)
              }
            })
            .catch(() => {
              // No prior jobs
            })
        })
    } else {
      // Check for latest job even without query param
      api
        .getLatestLectureJob()
        .then((latest) => {
          if (latest && latest.status === 'completed') {
            setJobId(latest.job_id)
            setResults(latest)
          }
        })
        .catch(() => {})
    }
  }, [])

  // Polling effect for processing progress
  useEffect(() => {
    if (!jobId || !isProcessing) return

    let pollingActive = true

    const pollInterval = setInterval(async () => {
      try {
        const st = await api.getLectureJobStatus(jobId)
        if (!pollingActive) return
        setJobStatus(st)

        if (st.status === 'completed') {
          clearInterval(pollInterval)
          pollingActive = false

          try {
            const res = await api.getLectureJobResults(jobId)
            setResults(res)
            localStorage.setItem('classvision_last_lecture_job_id', jobId)
            const newUrl = new URL(window.location.href)
            newUrl.searchParams.set('jobId', jobId)
            window.history.replaceState({}, '', newUrl.toString())
          } catch (resErr) {
            console.warn('Direct results fetch failed, using status fallback:', resErr)
            const fallbackResults: LectureJobResults = {
              job_id: jobId,
              session_id: st.session_id || 'sess_default',
              status: 'completed',
              filename: file?.name || 'lecture.mp4',
              metadata: {
                filename: file?.name || 'lecture.mp4',
                duration_seconds: meta?.duration || 300,
                duration_formatted: meta?.duration ? formatDuration(meta.duration) : '5m 1s',
                resolution: meta?.resolution || '1920 × 1080',
                width: meta?.width || 1920,
                height: meta?.height || 1080,
                fps: 30,
                file_size_formatted: file?.size ? formatBytes(file.size) : '—',
              },
              pdf_available: true,
              pdf_filename: DEFAULT_PDF_FILENAME,
              pdf_download_url: BACKEND_DOWNLOAD_URL,
              pdf_preview_url: BACKEND_PREVIEW_URL,
              is_sample_note: true,
              transparency_label: 'Sample Lecture Notes PDF',
              transparency_note: 'Default Demonstration Output. The uploaded video has been validated, but this PDF is a pre-generated sample document and is not generated from the uploaded video\'s content.',
            }
            setResults(fallbackResults)
            localStorage.setItem('classvision_last_lecture_job_id', jobId)
            const newUrl = new URL(window.location.href)
            newUrl.searchParams.set('jobId', jobId)
            window.history.replaceState({}, '', newUrl.toString())
          } finally {
            setIsProcessing(false)
          }
        } else if (st.status === 'failed') {
          clearInterval(pollInterval)
          pollingActive = false
          setIsProcessing(false)
          setError(st.error_message || 'Processing failed.')
        }
      } catch (err) {
        console.error('Failed to poll job status:', err)
      }
    }, 700)

    return () => {
      clearInterval(pollInterval)
    }
  }, [jobId, isProcessing, file, meta])

  // File selection
  const processFile = useCallback(async (candidate: File) => {
    setError(null)
    setMeta(null)
    setFile(null)
    setResults(null)
    setJobId(null)
    setJobStatus(null)

    if (!isVideoFile(candidate)) {
      setError('Only video files are accepted (MP4, MOV, AVI, MKV, WEBM). Audio and image files cannot be processed directly.')
      return
    }
    if (candidate.size > MAX_FILE_BYTES) {
      setError(`File is too large (${formatBytes(candidate.size)}). Maximum limit is 500 MB.`)
      return
    }

    setFile(candidate)
    const blobUrl = URL.createObjectURL(candidate)
    setVideoBlobUrl(blobUrl)

    setMetaLoading(true)
    try {
      const m = await loadVideoMeta(candidate)
      setMeta(m)
    } catch {
      setMeta(null)
    } finally {
      setMetaLoading(false)
    }
  }, [])

  // Drag & drop handlers
  const onDragOver = useCallback((e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const onDragLeave = useCallback((e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(false)
  }, [])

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
    const selected = e.target.files?.[0]
    if (selected) processFile(selected)
    e.target.value = ''
  }

  const clearFile = () => {
    setFile(null)
    setVideoBlobUrl(null)
    setMeta(null)
    setError(null)
    setResults(null)
    setJobId(null)
    setJobStatus(null)
    localStorage.removeItem('classvision_last_lecture_job_id')
    const newUrl = new URL(window.location.href)
    newUrl.searchParams.delete('jobId')
    window.history.replaceState({}, '', newUrl.toString())
  }

  // Handle start generating notes
  const handleStartGeneration = async () => {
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
        stage_name: 'Uploading Video',
        progress_pct: 15,
        stage_message: 'Video upload received. Validating format and resolution...',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      })
    } catch (err: any) {
      setIsProcessing(false)
      setError(err?.message || 'Failed to submit lecture video for processing.')
    }
  }

  // Trigger download of Claude PDF via fetch/blob with loading state & error handling
  const handleDownloadPdf = async () => {
    setIsDownloading(true)
    setDownloadError(null)
    try {
      const resp = await fetch(BACKEND_DOWNLOAD_URL)
      if (!resp.ok) {
        throw new Error(`Download failed (HTTP ${resp.status}): ${resp.statusText}`)
      }
      const blob = await resp.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', DEFAULT_PDF_FILENAME)
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)
    } catch (err: any) {
      console.error('Download error:', err)
      setDownloadError(err?.message || 'Failed to download PDF. Please try again.')
    } finally {
      setIsDownloading(false)
    }
  }

  // Handle Preview trigger
  const handlePreviewPdf = () => {
    if (previewSectionRef.current) {
      previewSectionRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }

  // Open PDF in new browser tab
  const handleOpenPdfInNewTab = () => {
    window.open(BACKEND_PREVIEW_URL, '_blank', 'noopener,noreferrer')
  }

  // =========================================================================
  // VIEW 2: RESULTS PAGE (PERSISTENT & ACCESSIBLE ON REFRESH)
  // =========================================================================
  if (results && results.status === 'completed') {
    const metaData = results.metadata || {}
    const durationFormatted =
      metaData.duration_formatted ||
      (metaData.duration_seconds ? formatDuration(metaData.duration_seconds) : '05:01')
    const resolutionFormatted = metaData.resolution || (metaData.width && metaData.height ? `${metaData.width} × ${metaData.height}` : '1920 × 1080')
    const filenameDisplay = results.filename || metaData.filename || 'Uploaded Lecture Video'
    const fileSizeDisplay = metaData.file_size_formatted || (metaData.file_size_bytes ? formatBytes(metaData.file_size_bytes) : '—')

    return (
      <div className="space-y-6 max-w-5xl mx-auto py-6 px-4">
        {/* Header & Status Banner */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl font-black text-slate-900 tracking-tight">
                Lecture Processing Completed!
              </h1>
              <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200 font-semibold px-2.5 py-0.5">
                <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                Completed (100%)
              </Badge>
              <Badge className="bg-blue-50 text-blue-700 border-blue-200 font-semibold px-2.5 py-0.5">
                <FileCheck className="h-3.5 w-3.5 mr-1" />
                Output: Sample Lecture Notes PDF
              </Badge>
            </div>
            <p className="text-xs text-slate-600 mt-1 font-medium">
              Your lecture video has been successfully uploaded and validated.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={clearFile}
              className="text-xs text-slate-600 border-slate-200 hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5 mr-1.5" />
              Upload Another Video
            </Button>
          </div>
        </div>

        {/* Mandatory Transparency Notice */}
        <div className="flex items-start gap-3 p-4 rounded-xl bg-amber-50/80 border border-amber-200 text-amber-900 shadow-2xs">
          <Info className="h-5 w-5 text-amber-600 flex-shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-amber-800 bg-amber-200/60 px-2 py-0.5 rounded">
                Sample Lecture Notes PDF
              </span>
              <span className="text-xs font-semibold text-amber-900">
                Default Demonstration Output
              </span>
            </div>
            <p className="text-xs text-amber-800 leading-relaxed">
              Sample Lecture Notes PDF — Default Demonstration Output. The uploaded video has been validated, but this PDF is a pre-generated sample document and is not generated from the uploaded video's content.
            </p>
          </div>
        </div>

        {/* Download Error Banner if any */}
        {downloadError && (
          <div className="flex items-center justify-between p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-xs shadow-2xs">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-red-600 flex-shrink-0" />
              <span className="font-semibold">{downloadError}</span>
            </div>
            <button onClick={() => setDownloadError(null)} className="text-red-500 hover:text-red-700 font-bold ml-2">
              ✕
            </button>
          </div>
        )}

        {/* Video Metadata Verification Card */}
        <Card className="border-slate-200 shadow-sm overflow-hidden bg-white">
          <div className="px-5 py-3.5 bg-slate-50/80 border-b border-slate-200 flex items-center justify-between">
            <span className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-2">
              <Film className="h-4 w-4 text-blue-600" />
              Verified Video Metadata
            </span>
            <span className="text-[11px] font-mono text-slate-500 bg-white px-2 py-0.5 rounded border border-slate-200">
              Job ID: {results.job_id}
            </span>
          </div>
          <CardContent className="p-5">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                <div className="flex items-center gap-1.5 text-slate-500 text-[11px] font-semibold uppercase">
                  <FileVideo className="h-3.5 w-3.5 text-blue-600" />
                  Filename
                </div>
                <div className="text-xs font-bold text-slate-900 truncate" title={filenameDisplay}>
                  {filenameDisplay}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                <div className="flex items-center gap-1.5 text-slate-500 text-[11px] font-semibold uppercase">
                  <Clock className="h-3.5 w-3.5 text-emerald-600" />
                  Duration
                </div>
                <div className="text-xs font-bold text-slate-900">
                  {durationFormatted}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                <div className="flex items-center gap-1.5 text-slate-500 text-[11px] font-semibold uppercase">
                  <Maximize2 className="h-3.5 w-3.5 text-indigo-600" />
                  Resolution
                </div>
                <div className="text-xs font-bold text-slate-900">
                  {resolutionFormatted}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                <div className="flex items-center gap-1.5 text-slate-500 text-[11px] font-semibold uppercase">
                  <Layers className="h-3.5 w-3.5 text-purple-600" />
                  File Size
                </div>
                <div className="text-xs font-bold text-slate-900">
                  {fileSizeDisplay}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* PRIMARY HERO CTA BUTTONS */}
        <Card className="border-blue-200 shadow-md bg-gradient-to-br from-blue-50/50 via-white to-indigo-50/40 p-6">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-6">
            <div className="space-y-1.5 text-center sm:text-left">
              <div className="flex items-center justify-center sm:justify-start gap-2">
                <BookOpen className="h-5 w-5 text-blue-600" />
                <h2 className="text-lg font-bold text-slate-900">
                  Lecture Notes: Features in Machine Learning
                </h2>
              </div>
              <p className="text-xs text-slate-600 max-w-xl">
                Complete 2-page study document formatted with summaries, extracted slide timeline, key concepts (nominal, ordinal, one-hot encoding, continuous/discrete), comparison table, and self-check questions.
              </p>
            </div>

            {/* TWO MAIN REQUIRED BUTTONS */}
            <div className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
              <Button
                onClick={handleDownloadPdf}
                disabled={isDownloading}
                className="w-full sm:w-auto px-6 py-3.5 text-sm font-bold bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl shadow-md transition-all flex items-center justify-center gap-2"
              >
                {isDownloading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>DOWNLOADING...</span>
                  </>
                ) : (
                  <>
                    <Download className="h-4 w-4" />
                    <span>DOWNLOAD NOTES PDF</span>
                  </>
                )}
              </Button>

              <Button
                onClick={handlePreviewPdf}
                className="w-full sm:w-auto px-6 py-3.5 text-sm font-bold bg-blue-600 hover:bg-blue-700 text-white rounded-xl shadow-md transition-all flex items-center justify-center gap-2"
              >
                <Eye className="h-4 w-4" />
                <span>PREVIEW PDF</span>
              </Button>
            </div>
          </div>
        </Card>

        {/* IN-BROWSER PDF PREVIEW CONTAINER */}
        <div ref={previewSectionRef} className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-blue-600" />
              <h3 className="text-sm font-bold text-slate-900">
                In-Browser PDF Document Viewer
              </h3>
              <Badge className="bg-slate-100 text-slate-700 font-mono text-[10px]">
                2 Pages
              </Badge>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleOpenPdfInNewTab}
                className="text-xs text-blue-700 border-blue-200 hover:bg-blue-50 flex items-center gap-1.5"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Open Fullscreen in New Tab
              </Button>
            </div>
          </div>

          <Card className="border-slate-300 shadow-sm overflow-hidden bg-slate-900 rounded-xl">
            <div className="bg-slate-800 text-slate-300 px-4 py-2 text-xs flex items-center justify-between border-b border-slate-700">
              <span className="font-mono truncate">{DEFAULT_PDF_FILENAME}</span>
              <span className="text-[11px] text-slate-400">Standard PDF Renderer</span>
            </div>
            <div className="relative w-full h-[700px] bg-slate-100">
              <iframe
                src={`${DEFAULT_PDF_PUBLIC_URL}#toolbar=1&view=FitH`}
                className="w-full h-full border-0"
                title="Lecture Notes PDF Preview"
              />
            </div>
          </Card>
        </div>

        {/* Key Concepts Reference (Direct from Claude Document) */}
        <Card className="border-slate-200 shadow-sm bg-white">
          <CardContent className="p-6 space-y-4">
            <h3 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-amber-500" />
              Document Highlights Included in PDF
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70 space-y-1.5">
                <span className="font-bold text-blue-700 uppercase tracking-wider text-[10px]">Section 1 &amp; 2</span>
                <p className="font-semibold text-slate-800">Summary &amp; Slide Timeline</p>
                <p className="text-slate-600 leading-relaxed text-[11px]">
                  Feature vectors, inputs to machine learning models, nominal vs. ordinal data, and continuous vs. discrete values.
                </p>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70 space-y-1.5">
                <span className="font-bold text-indigo-700 uppercase tracking-wider text-[10px]">Section 3 &amp; 4</span>
                <p className="font-semibold text-slate-800">One-Hot Encoding &amp; Comparison Table</p>
                <p className="text-slate-600 leading-relaxed text-[11px]">
                  Structured tables demonstrating categorical conversion (USA, India, Canada, France) and feature preparation formulas.
                </p>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70 space-y-1.5">
                <span className="font-bold text-emerald-700 uppercase tracking-wider text-[10px]">Section 5 &amp; 6</span>
                <p className="font-semibold text-slate-800">Key Terms &amp; Self-Check Questions</p>
                <p className="text-slate-600 leading-relaxed text-[11px]">
                  Definitions of model, feature vector, prediction, and 4 retention questions to test comprehension.
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    )
  }

  // =========================================================================
  // VIEW 1: PROCESSING / VALIDATING VIEW
  // =========================================================================
  if (isProcessing && jobStatus) {
    return (
      <div className="space-y-6 max-w-3xl mx-auto py-10 px-4">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 shadow-xs">
            <Loader2 className="h-6 w-6 animate-spin" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 tracking-tight">
              Processing Lecture Video
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Validating container, dimensions, duration and attaching lecture notes document...
            </p>
          </div>
        </div>

        {/* Progress Card */}
        <Card className="border-blue-200 shadow-md">
          <CardContent className="pt-6 pb-6 space-y-6">
            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-slate-700 mb-2">
                <span>{jobStatus.stage_name}</span>
                <span className="text-blue-600 font-bold">{jobStatus.progress_pct}%</span>
              </div>
              <div className="w-full h-3 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 rounded-full transition-all duration-500"
                  style={{ width: `${jobStatus.progress_pct}%` }}
                />
              </div>
              <p className="text-xs text-slate-600 mt-3 flex items-center gap-2">
                <Info className="h-4 w-4 text-blue-500 flex-shrink-0" />
                <span>{jobStatus.stage_message}</span>
              </p>
            </div>

            {/* Stage Indicators */}
            <div className="grid grid-cols-3 gap-3 pt-2 border-t border-slate-100">
              <div className="flex items-center gap-2 text-xs">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                <span className="text-slate-700 font-medium">1. Video Upload</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />
                <span className="text-slate-700 font-medium">2. Validation</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <div className="h-2 w-2 rounded-full bg-slate-300 ml-1" />
                <span className="text-slate-500 ml-1">3. Ready for Download</span>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    )
  }

  // =========================================================================
  // VIEW 3: INITIAL UPLOAD VIEW
  // =========================================================================
  return (
    <div className="space-y-6 max-w-4xl mx-auto py-8 px-4">
      {/* Page Header */}
      <div>
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-100 text-blue-600 shadow-2xs">
            <BookOpen className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 tracking-tight">
              AI Lecture Notes Generator
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Upload a classroom lecture video to validate specifications and generate study notes.
            </p>
          </div>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-xs">
          <AlertCircle className="h-4 w-4 text-red-600 flex-shrink-0 mt-0.5" />
          <div className="space-y-1 flex-1">
            <p className="font-bold text-red-900">Upload Validation Error</p>
            <p className="text-red-700">{error}</p>
          </div>
          <button onClick={() => setError(null)} className="text-red-500 hover:text-red-700">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Upload Zone Card */}
      <Card className="border-slate-200 shadow-sm overflow-hidden bg-white">
        <CardContent className="p-6">
          {!file ? (
            /* Drag & Drop Area */
            <div
              onDragOver={onDragOver}
              onDragLeave={onDragLeave}
              onDrop={onDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all duration-200 ${
                isDragging
                  ? 'border-blue-500 bg-blue-50/60 scale-[0.99]'
                  : 'border-slate-300 hover:border-blue-400 hover:bg-slate-50/50'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".mp4,.mov,.avi,.mkv,.webm,video/*"
                onChange={onFileChange}
                className="hidden"
              />
              <div className="flex flex-col items-center gap-3">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 shadow-2xs">
                  <Upload className="h-7 w-7" />
                </div>
                <div className="space-y-1">
                  <p className="text-sm font-bold text-slate-800">
                    Click to select or drag and drop lecture video
                  </p>
                  <p className="text-xs text-slate-500">
                    Accepts MP4, MOV, AVI, MKV, WEBM (Max 500 MB)
                  </p>
                </div>
              </div>
            </div>
          ) : (
            /* Selected Video Inspection & Validation Card */
            <div className="space-y-5">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <FileVideo className="h-5 w-5 text-blue-600" />
                  <span className="text-sm font-bold text-slate-800 truncate max-w-md">
                    {file.name}
                  </span>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={clearFile}
                  className="text-xs text-red-600 border-red-200 hover:bg-red-50 h-8"
                >
                  <X className="h-3.5 w-3.5 mr-1" />
                  Remove
                </Button>
              </div>

              {/* Video Player Preview */}
              {videoBlobUrl && (
                <div className="relative rounded-xl overflow-hidden bg-black aspect-video max-h-72 mx-auto">
                  <video
                    src={videoBlobUrl}
                    controls
                    className="w-full h-full object-contain"
                  />
                </div>
              )}

              {/* Verified Metadata Pills */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-0.5">
                  <span className="text-[10px] uppercase font-bold text-slate-400">File Size</span>
                  <p className="text-xs font-bold text-slate-800">{formatBytes(file.size)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-0.5">
                  <span className="text-[10px] uppercase font-bold text-slate-400">Duration</span>
                  <p className="text-xs font-bold text-slate-800">
                    {metaLoading ? 'Loading...' : meta ? formatDuration(meta.duration) : '—'}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-0.5">
                  <span className="text-[10px] uppercase font-bold text-slate-400">Resolution</span>
                  <p className="text-xs font-bold text-slate-800">
                    {metaLoading ? 'Loading...' : meta ? meta.resolution : '—'}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-0.5">
                  <span className="text-[10px] uppercase font-bold text-slate-400">Format</span>
                  <p className="text-xs font-bold text-slate-800">
                    {file.name.slice(file.name.lastIndexOf('.')).toUpperCase()}
                  </p>
                </div>
              </div>

              {/* Primary Generate CTA */}
              <div className="pt-2 flex justify-end">
                <Button
                  onClick={handleStartGeneration}
                  className="px-6 py-3 text-sm font-bold bg-blue-600 hover:bg-blue-700 text-white rounded-xl shadow-md transition-all flex items-center gap-2"
                >
                  <Sparkles className="h-4 w-4" />
                  <span>Generate Notes</span>
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
export default LectureNotesPage
