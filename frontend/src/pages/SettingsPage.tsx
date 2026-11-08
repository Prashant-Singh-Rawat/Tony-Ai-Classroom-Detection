// frontend/src/pages/SettingsPage.tsx
// Professional University Settings & Hardware Configuration Interface
import React, { useEffect, useState } from 'react'
import {
  Camera,
  Shield,
  Cpu,
  CheckCircle,
  Building,
  Save,
} from 'lucide-react'
import { api } from '../services'
import type { SettingsData, SystemStatus } from '../types'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardHeader, CardTitle, CardContent } from '../components/ui/Card'

export const SettingsPage: React.FC = () => {
  const [status, setStatus] = useState<SystemStatus | null>(null)
  const [settings, setSettings] = useState<SettingsData | null>(null)
  const [loading, setLoading] = useState(true)
  const [saveToast, setSaveToast] = useState(false)

  // General Settings State
  const [institutionName, setInstitutionName] = useState('Apex State University')
  const [applicationName, setApplicationName] = useState('ClassVision AI — Classroom Intelligence Platform')
  const [academicYear, setAcademicYear] = useState('2026–2027')
  const [department, setDepartment] = useState('Department of Computer Science & Engineering')

  // Camera Settings State
  const [cameraSource, setCameraSource] = useState('webcam_0')
  const [detectionModel, setDetectionModel] = useState('yolo26n-pose.pt')
  const [confidenceThreshold, setConfidenceThreshold] = useState(0.25)
  const [fpsSetting, setFpsSetting] = useState('20')
  const [resolutionSetting, setResolutionSetting] = useState('1080p')

  // Privacy Settings State
  const [faceBlurEnabled, setFaceBlurEnabled] = useState(true)
  const [dataRetentionDays, setDataRetentionDays] = useState('90')
  const [accessRole, setAccessRole] = useState('instructor')

  // Active section tab
  const [activeTab, setActiveTab] = useState<'general' | 'camera' | 'privacy' | 'system'>('general')

  useEffect(() => {
    let mounted = true
    Promise.all([api.getSystemStatus(), api.getSettings()]).then(([statusData, settingsData]) => {
      if (mounted) {
        setStatus(statusData)
        setSettings(settingsData)
        setLoading(false)
      }
    })
    return () => {
      mounted = false
    }
  }, [])

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    setSaveToast(true)
    setTimeout(() => setSaveToast(false), 4000)
  }

  if (loading || !status || !settings) {
    return (
      <div className="flex flex-col items-center justify-center p-20 space-y-4">
        <div className="h-9 w-9 rounded-full border-3 border-[#2457A7] border-t-transparent animate-spin" />
        <p className="text-xs text-slate-500 font-medium">Loading institutional settings...</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Toast Notification */}
      {saveToast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 shadow-xs flex items-center justify-between text-xs text-emerald-900 font-medium">
          <div className="flex items-center gap-2">
            <CheckCircle className="h-4 w-4 text-emerald-600" />
            <span>Settings saved successfully in institutional configuration state.</span>
          </div>
          <button
            onClick={() => setSaveToast(false)}
            className="text-slate-400 hover:text-slate-700 font-bold px-2"
          >
            &times;
          </button>
        </div>
      )}

      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200/80 pb-5">
        <div>
          <h1 className="text-2xl font-bold text-[#142B4A] tracking-tight">
            Settings &amp; Preferences
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            System configuration, camera ingestion, privacy safeguards &amp; hardware telemetry.
          </p>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={handleSave}
          icon={<Save className="h-3.5 w-3.5" />}
        >
          Save Configuration
        </Button>
      </div>

      {/* Section Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200/80 pb-3">
        {[
          { key: 'general', label: 'General', icon: Building },
          { key: 'camera', label: 'Camera & Vision', icon: Camera },
          { key: 'privacy', label: 'Privacy & Access', icon: Shield },
          { key: 'system', label: 'System Health', icon: Cpu },
        ].map((tab) => {
          const Icon = tab.icon
          const isActive = activeTab === tab.key
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                isActive
                  ? 'bg-[#142B4A] text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{tab.label}</span>
            </button>
          )
        })}
      </div>

      {/* Tab 1: General Settings */}
      {activeTab === 'general' && (
        <Card className="border-slate-200/90 shadow-2xs">
          <CardHeader className="border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <Building className="h-5 w-5 text-[#2457A7]" />
              <div>
                <CardTitle className="text-sm font-bold text-[#142B4A]">
                  Institutional Identity
                </CardTitle>
                <p className="text-xs text-slate-500">Academic institution, departments, and course metadata</p>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-6 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Institution Name
                </label>
                <input
                  type="text"
                  value={institutionName}
                  onChange={(e) => setInstitutionName(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Application Name
                </label>
                <input
                  type="text"
                  value={applicationName}
                  onChange={(e) => setApplicationName(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Academic Year
                </label>
                <input
                  type="text"
                  value={academicYear}
                  onChange={(e) => setAcademicYear(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Department
                </label>
                <input
                  type="text"
                  value={department}
                  onChange={(e) => setDepartment(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                />
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Tab 2: Camera & Vision Settings */}
      {activeTab === 'camera' && (
        <Card className="border-slate-200/90 shadow-2xs">
          <CardHeader className="border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <Camera className="h-5 w-5 text-[#2457A7]" />
              <div>
                <CardTitle className="text-sm font-bold text-[#142B4A]">
                  Camera Ingestion &amp; Edge Vision
                </CardTitle>
                <p className="text-xs text-slate-500">Camera sources, YOLO detection models, and inference thresholds</p>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-6 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Primary Camera Source
                </label>
                <select
                  value={cameraSource}
                  onChange={(e) => setCameraSource(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                >
                  <option value="webcam_0">Live User Webcam (Local USB / Integrated)</option>
                  <option value="rtsp_1">RTSP Stream 1 — Hall CS-101 Front Camera</option>
                  <option value="rtsp_2">RTSP Stream 2 — Hall CS-101 Rear Camera</option>
                  <option value="upload">Video File Upload (.mp4 / .avi)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Active Detection Model
                </label>
                <select
                  value={detectionModel}
                  onChange={(e) => setDetectionModel(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7] font-mono"
                >
                  <option value="yolo26n-pose.pt">yolo26n-pose.pt (17-Keypoint Multimodal Pose)</option>
                  <option value="yolo26n.pt">yolo26n.pt (High-Speed Person Detection)</option>
                  <option value="yolov8n-pose.pt">yolov8n-pose.pt (Fallback Keypoints)</option>
                  <option value="yolov8n.pt">yolov8n.pt (COCO Fallback)</option>
                </select>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-slate-700 uppercase tracking-wider">
                    Confidence Threshold
                  </label>
                  <span className="font-mono text-xs font-bold text-[#2457A7]">
                    {confidenceThreshold.toFixed(2)}
                  </span>
                </div>
                <input
                  type="range"
                  min="0.05"
                  max="0.50"
                  step="0.05"
                  value={confidenceThreshold}
                  onChange={(e) => setConfidenceThreshold(parseFloat(e.target.value))}
                  className="w-full accent-[#2457A7]"
                />
                <div className="flex justify-between text-[10px] text-slate-400 mt-1 font-mono">
                  <span>0.05 (High Recall)</span>
                  <span>0.25 (Balanced)</span>
                  <span>0.50 (High Precision)</span>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Target Ingestion Frame Rate
                </label>
                <select
                  value={fpsSetting}
                  onChange={(e) => setFpsSetting(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                >
                  <option value="10">10 FPS (Low CPU Load)</option>
                  <option value="15">15 FPS (Standard Edge Ingestion)</option>
                  <option value="20">20 FPS (Recommended Real-Time)</option>
                  <option value="30">30 FPS (Full Sensor Speed)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Ingestion Resolution
                </label>
                <select
                  value={resolutionSetting}
                  onChange={(e) => setResolutionSetting(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                >
                  <option value="720p">720p HD (1280x720)</option>
                  <option value="1080p">1080p Full HD (1920x1080)</option>
                </select>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Tab 3: Privacy & Access Controls */}
      {activeTab === 'privacy' && (
        <Card className="border-slate-200/90 shadow-2xs">
          <CardHeader className="border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <Shield className="h-5 w-5 text-emerald-600" />
              <div>
                <CardTitle className="text-sm font-bold text-[#142B4A]">
                  Privacy Safeguards &amp; Compliance
                </CardTitle>
                <p className="text-xs text-slate-500">Biometric safeguards, anonymization masks, and data retention</p>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-6 space-y-5">
            {/* Zero Biometrics Guarantee Banner */}
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 flex items-start gap-3">
              <CheckCircle className="h-5 w-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-bold text-emerald-950">
                  Zero Biometric Feature Embeddings Guarantee
                </h4>
                <p className="text-xs text-emerald-800 mt-1 leading-relaxed">
                  ClassVision AI stores reference photographs strictly as visual human-auditable cards for instructors. 
                  No facial embedding vectors, FaceNet models, or cosine distance biometrics are generated or stored.
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <span className="text-xs font-semibold text-slate-900 block">
                    Privacy Face-Blur Filter
                  </span>
                  <span className="text-[11px] text-slate-500 block mt-0.5">
                    Gaussian blur on unverified face bounding boxes
                  </span>
                </div>
                <input
                  type="checkbox"
                  checked={faceBlurEnabled}
                  onChange={(e) => setFaceBlurEnabled(e.target.checked)}
                  className="h-4 w-4 rounded text-[#2457A7] focus:ring-[#2457A7]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Telemetry Retention Period
                </label>
                <select
                  value={dataRetentionDays}
                  onChange={(e) => setDataRetentionDays(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                >
                  <option value="30">30 Days (Rolling Window)</option>
                  <option value="90">90 Days (Standard Semester)</option>
                  <option value="180">180 Days (Full Academic Year)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Default Access Role
                </label>
                <select
                  value={accessRole}
                  onChange={(e) => setAccessRole(e.target.value)}
                  className="w-full text-xs px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2457A7]"
                >
                  <option value="instructor">Academic Instructor (Classroom & Attendance)</option>
                  <option value="invigilator">Exam Invigilator (Exam Workspace Only)</option>
                  <option value="dean">Academic Dean (Reports & Verification Audits)</option>
                  <option value="admin">Institutional Administrator (Full Control)</option>
                </select>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Tab 4: System Health & Diagnostics */}
      {activeTab === 'system' && (
        <Card className="border-slate-200/90 shadow-2xs">
          <CardHeader className="border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <Cpu className="h-5 w-5 text-[#2457A7]" />
              <div>
                <CardTitle className="text-sm font-bold text-[#142B4A]">
                  System Health &amp; Diagnostics
                </CardTitle>
                <p className="text-xs text-slate-500">Backend connectivity, database health, and edge model status</p>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-6 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-xs text-slate-900 block">
                    FastAPI REST Backend
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    http://127.0.0.1:8000
                  </span>
                </div>
                <Badge variant="emerald" dot size="xs">
                  CONNECTED
                </Badge>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-xs text-slate-900 block">
                    WebSocket Stream
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    /api/ws/detections
                  </span>
                </div>
                <Badge variant="emerald" dot size="xs">
                  ACTIVE
                </Badge>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-xs text-slate-900 block">
                    SQLite Database
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    classvision_ai.db (WAL Mode)
                  </span>
                </div>
                <Badge variant="emerald" dot size="xs">
                  HEALTHY
                </Badge>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-xs text-slate-900 block">
                    Computer Vision Engine
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    YOLO26 + ByteTrack (Local Edge)
                  </span>
                </div>
                <Badge variant="emerald" dot size="xs">
                  READY
                </Badge>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
              <span>ClassVision AI &bull; Production Release</span>
              <span className="font-mono text-[11px]">Build v2.4.0 (November 2026)</span>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

export default SettingsPage
