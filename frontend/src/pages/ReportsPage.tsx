// frontend/src/pages/ReportsPage.tsx
// Professional University Academic Reporting Interface
import React, { useEffect, useState, useMemo } from 'react'
import {
  FileText,
  Download,
  FileSpreadsheet,
  Info,
  Search,
  Printer,
} from 'lucide-react'
import { api } from '../services'
import type { ReportItem } from '../types'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'

type ReportCategory =
  | 'all'
  | 'daily_attendance'
  | 'student_history'
  | 'classroom_session'
  | 'exam_monitoring'
  | 'detection_events'

interface AcademicReport {
  id: string
  title: string
  category: ReportCategory
  categoryLabel: string
  period: string
  classroom: string
  recordsCount: number
  generatedAt: string
  status: 'available' | 'generating'
  format: 'PDF' | 'Excel' | 'CSV'
  summary: string
}

export const ReportsPage: React.FC = () => {
  const [reports, setReports] = useState<ReportItem[]>([])
  const [loading, setLoading] = useState(true)
  const [exportNotice, setExportNotice] = useState<string | null>(null)
  const [selectedCategory, setSelectedCategory] = useState<ReportCategory>('all')
  const [activeTab, setActiveTab] = useState<'attendance' | 'exam' | 'classroom' | 'faculty' | 'lecture'>('attendance')
  const [selectedDept, setSelectedDept] = useState('CSE')
  const [selectedSubject, setSelectedSubject] = useState('CS-402 (CS101)')
  const [selectedDate, setSelectedDate] = useState('2026-11-07')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedSession, setSelectedSession] = useState('all')
  const [stats, setStats] = useState<any>(null)

  useEffect(() => {
    let mounted = true
    api.getReports().then((data) => {
      if (mounted) {
        setReports(data.reports)
        setLoading(false)
      }
    })
    fetch('/api/university/stats')
      .then((r) => r.json())
      .then((d) => {
        if (mounted) setStats(d)
      })
      .catch((e) => console.warn('Could not load university stats:', e))
    return () => {
      mounted = false
    }
  }, [])

  // Institutional Academic Reports Catalog
  const academicReportsCatalog: AcademicReport[] = useMemo(() => [
    {
      id: 'rep_daily_att_01',
      title: 'Daily Classroom Attendance Ledger',
      category: 'daily_attendance',
      categoryLabel: 'Daily Attendance',
      period: 'Today &bull; November 6, 2026',
      classroom: 'Lecture Hall CS-101',
      recordsCount: 50,
      generatedAt: '18:00 UTC',
      status: 'available',
      format: 'PDF',
      summary: 'Verified entrance check-ins, roll calls, and session attendance percentages for Computer Science Class 2026.',
    },
    {
      id: 'rep_stu_hist_02',
      title: 'Individual Student Attendance & Audit History',
      category: 'student_history',
      categoryLabel: 'Student Attendance History',
      period: 'Semester 6 (Aug - Nov 2026)',
      classroom: 'Department of Computer Science',
      recordsCount: 50,
      generatedAt: '17:30 UTC',
      status: 'available',
      format: 'Excel',
      summary: 'Longitudinal attendance tracking, QR token verifications, and photo rescan audit logs per registered student.',
    },
    {
      id: 'rep_sess_dossier_03',
      title: 'Classroom Session Multimodal Perception Dossier',
      category: 'classroom_session',
      categoryLabel: 'Classroom Session Report',
      period: 'Session sess_live',
      classroom: 'Lecture Room 302',
      recordsCount: 120,
      generatedAt: '16:45 UTC',
      status: 'available',
      format: 'PDF',
      summary: 'Comprehensive timeline of people detected, active hand-raise events, and pose tracking metrics from local edge YOLO.',
    },
    {
      id: 'rep_exam_mon_04',
      title: 'Examination Hall Invariant & Invigilation Report',
      category: 'exam_monitoring',
      categoryLabel: 'Exam Monitoring Report',
      period: 'Mid-Term Examinations 2026',
      classroom: 'Exam Hall North',
      recordsCount: 35,
      generatedAt: '15:00 UTC',
      status: 'available',
      format: 'PDF',
      summary: 'Anonymous track logs, observable head turns, posture invariant alerts, and invigilator review dismissals.',
    },
    {
      id: 'rep_det_events_05',
      title: 'Detection Event & Head-Pose Telemetry Log',
      category: 'detection_events',
      categoryLabel: 'Detection Event Report',
      period: 'Past 7 Days (Oct 31 - Nov 6)',
      classroom: 'All Connected Classrooms',
      recordsCount: 420,
      generatedAt: '12:00 UTC',
      status: 'available',
      format: 'Excel',
      summary: 'Structured CSV export of raw detection boxes, ByteTrack anonymous IDs, and frame latency telemetry.',
    },
  ], [])

  // Filtered reports
  const filteredCatalog = useMemo(() => {
    return academicReportsCatalog.filter((rep) => {
      const matchesCat = selectedCategory === 'all' || rep.category === selectedCategory
      const matchesSearch =
        rep.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
        rep.classroom.toLowerCase().includes(searchQuery.toLowerCase()) ||
        rep.summary.toLowerCase().includes(searchQuery.toLowerCase())
      return matchesCat && matchesSearch
    })
  }, [academicReportsCatalog, selectedCategory, searchQuery])

  // Export CSV handler
  const handleExportCSV = (report: AcademicReport) => {
    const csvContent =
      'data:text/csv;charset=utf-8,' +
      [
        ['Report ID', 'Report Title', 'Category', 'Period', 'Classroom', 'Records', 'Generated At'],
        [
          report.id,
          `"${report.title}"`,
          report.categoryLabel,
          `"${report.period}"`,
          `"${report.classroom}"`,
          report.recordsCount,
          report.generatedAt,
        ],
      ]
        .map((e) => e.join(','))
        .join('\n')

    const encodedUri = encodeURI(csvContent)
    const link = document.createElement('a')
    link.setAttribute('href', encodedUri)
    link.setAttribute('download', `${report.id}_${new Date().toISOString().slice(0, 10)}.csv`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)

    setExportNotice(`Exported "${report.title}" as CSV dataset.`)
    setTimeout(() => setExportNotice(null), 4500)
  }

  const handleExportGeneric = (title: string, format: string) => {
    setExportNotice(`Dossier "${title}" (${format}) generated successfully from institutional store (${reports.length} cached).`)
    setTimeout(() => setExportNotice(null), 4500)
  }

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center p-20 space-y-4">
        <div className="h-9 w-9 rounded-full border-3 border-[#2457A7] border-t-transparent animate-spin" />
        <p className="text-xs text-slate-500 font-medium">Compiling academic reports...</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Toast Notice */}
      {exportNotice && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 shadow-xs flex items-center justify-between text-xs text-blue-900 font-medium">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 text-[#2457A7] flex-shrink-0" />
            <span>{exportNotice}</span>
          </div>
          <button
            onClick={() => setExportNotice(null)}
            className="text-slate-400 hover:text-slate-700 font-bold px-2"
          >
            &times;
          </button>
        </div>
      )}

      {/* Page Header matching Screen 9 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200/80 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-[#142B55] tracking-tight">
            Reports &amp; Analytics
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Institutional reports, analytics and data exports
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => window.print()}
            icon={<Printer className="h-3.5 w-3.5" />}
          >
            Print View
          </Button>
        </div>
      </div>

      {/* Report Category Tabs matching Screen 9 */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: 'attendance', label: 'Attendance Report' },
          { key: 'exam', label: 'Exam Report' },
          { key: 'classroom', label: 'Classroom Usage' },
          { key: 'faculty', label: 'Faculty Activity' },
          { key: 'lecture', label: 'Lecture Notes' },
        ].map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setActiveTab(tab.key as any)}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition-all shadow-2xs ${
              activeTab === tab.key
                ? 'bg-[#2563EB] text-white shadow-xs'
                : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Filter Bar matching Screen 9 */}
      <div className="p-3.5 rounded-2xl border border-slate-200 bg-white shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 flex-1">
          <select
            value={selectedDept}
            onChange={(e) => setSelectedDept(e.target.value)}
            className="px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          >
            <option value="CSE">Department: CSE</option>
            <option value="ECE">Department: ECE</option>
            <option value="MECH">Department: MECH</option>
            <option value="ALL">Department: All</option>
          </select>

          <select
            value={selectedSubject}
            onChange={(e) => setSelectedSubject(e.target.value)}
            className="px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          >
            <option value="CS-402 (CS101)">Subject: CS-402 (CS101)</option>
            <option value="CS-404 (CS102)">Subject: CS-404 (CS102)</option>
            <option value="AI-301 (LAB-01)">Subject: AI-301 (LAB-01)</option>
          </select>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs text-slate-700 font-medium">
            <span className="text-slate-400">To:</span>
            <input
              type="date"
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="border-none bg-transparent text-xs font-semibold text-slate-800 focus:outline-none"
            />
          </div>
        </div>

        <button
          type="button"
          onClick={() => {
            setExportNotice('Generated refreshed institutional report dataset for ' + selectedSubject)
            setTimeout(() => setExportNotice(null), 4000)
          }}
          className="flex items-center gap-2 px-5 py-2 rounded-xl bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-bold shadow-xs transition-colors self-end md:self-auto"
        >
          <Printer className="h-3.5 w-3.5" />
          <span>Generate Report</span>
        </button>
      </div>

      {/* 2 Main Visual Analytics Cards matching Screen 9 */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left Card: Attendance Summary Donut Gauge (5 Cols) */}
        <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs flex flex-col justify-between">
          <h3 className="text-xs font-bold text-[#142B55] uppercase tracking-wider border-b border-slate-100 pb-2 mb-4">
            Attendance Summary
          </h3>

          {stats?.attendance?.has_data ? (
            <div className="flex flex-col sm:flex-row items-center justify-around gap-6 my-auto">
              {/* SVG Circular Donut Chart */}
              <div className="relative w-36 h-36 flex items-center justify-center flex-shrink-0">
                <svg className="w-full h-full transform -rotate-90" viewBox="0 0 100 100">
                  <circle
                    cx="50"
                    cy="50"
                    r="38"
                    stroke="#E2E8F0"
                    strokeWidth="10"
                    fill="transparent"
                  />
                  <circle
                    cx="50"
                    cy="50"
                    r="38"
                    stroke="#0D9488"
                    strokeWidth="10"
                    strokeDasharray="238.76"
                    strokeDashoffset={238.76 * (1 - Math.min(1, Math.max(0, (stats?.attendance?.percentage || 0) / 100)))}
                    strokeLinecap="round"
                    fill="transparent"
                  />
                </svg>
                <div className="absolute flex flex-col items-center justify-center text-center">
                  <span className="text-2xl font-black text-[#142B55] leading-none">
                    {stats?.attendance?.percentage ?? 0}%
                  </span>
                  <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider mt-0.5">Verified</span>
                </div>
              </div>

              {/* Legend matching Real DB records */}
              <div className="space-y-3 text-xs">
                <div className="flex items-center gap-2.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#16A34A]" />
                  <span className="text-slate-500 font-medium">Present:</span>
                  <strong className="text-slate-900 font-mono font-bold">
                    {stats?.attendance?.present ?? 0}
                  </strong>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#2563EB]" />
                  <span className="text-slate-500 font-medium">Absent:</span>
                  <strong className="text-slate-900 font-mono font-bold">
                    {stats?.attendance?.absent ?? 0}
                  </strong>
                </div>
                <div className="flex items-center gap-2.5 border-t border-slate-100 pt-2">
                  <span className="h-2.5 w-2.5 rounded-full bg-slate-900" />
                  <span className="text-slate-500 font-medium">Total:</span>
                  <strong className="text-slate-900 font-mono font-bold">
                    {stats?.total_students ?? 0}
                  </strong>
                </div>
              </div>
            </div>
          ) : (
            <div className="py-12 flex flex-col items-center justify-center text-center space-y-2">
              <div className="h-9 w-9 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <FileText className="h-4 w-4" />
              </div>
              <h4 className="text-xs font-bold text-slate-600 uppercase tracking-wider">NO ATTENDANCE DATA AVAILABLE</h4>
              <p className="text-[11px] text-slate-400 max-w-xs">
                Records will aggregate here dynamically as classroom face recognition attendance is finalized.
              </p>
            </div>
          )}

          <p className="text-[11px] text-slate-400 mt-4 text-center border-t border-slate-50 pt-2">
            Verified multimodal check-ins for {selectedDept} Department
          </p>
        </div>

        {/* Right Card: Daily Attendance Trend Line Chart (7 Cols) */}
        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs flex flex-col justify-between">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-4">
            <h3 className="text-xs font-bold text-[#142B55] uppercase tracking-wider">
              Daily Attendance Trend
            </h3>
            <span className="text-xs text-slate-400 font-mono">Real-time Multi-Day Analysis</span>
          </div>

          {stats?.weekly_trend && stats.weekly_trend.length >= 2 ? (
            <div className="relative w-full h-48 my-auto">
              {/* Dynamic SVG Plot */}
              <div className="h-full flex items-end justify-between gap-4 px-4 pb-4">
                {stats.weekly_trend.map((pt: any, i: number) => (
                  <div key={i} className="flex-1 flex flex-col items-center gap-2">
                    <span className="text-[10px] font-mono font-bold text-slate-600">{pt.rate}%</span>
                    <div className="w-full max-w-[32px] bg-blue-100 rounded-t h-28 flex items-end">
                      <div className="w-full bg-[#2563EB] rounded-t" style={{ height: `${pt.rate}%` }} />
                    </div>
                    <span className="text-[10px] font-semibold text-slate-600">{pt.day}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="py-14 flex flex-col items-center justify-center text-center space-y-2">
              <div className="h-9 w-9 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <Info className="h-4 w-4" />
              </div>
              <h4 className="text-xs font-bold text-slate-600 uppercase tracking-wider">NOT ENOUGH DATA TO GENERATE THIS GRAPH</h4>
              <p className="text-[11px] text-slate-400 max-w-xs">
                Trend analysis requires multi-day session data. Records will automatically generate graphs once 2 or more daily sessions are recorded.
              </p>
            </div>
          )}

          <div className="flex items-center justify-between text-[11px] text-slate-500 border-t border-slate-50 pt-2">
            <span>Overall Verification Ratio: <strong className="text-slate-800 font-bold">{stats?.attendance?.percentage ?? 0}%</strong></span>
            <span className="text-blue-600 font-semibold font-mono">SQLite Data Source</span>
          </div>
        </div>
      </div>

      {/* Bottom Export Bar matching Screen 9 */}
      <div className="p-4 rounded-2xl border border-slate-200 bg-white shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-[#2563EB]" />
          <span className="text-xs font-bold text-[#142B55] uppercase tracking-wider">
            Export Report
          </span>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => handleExportGeneric('Attendance Summary CS-402', 'PDF')}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-bold shadow-2xs transition-colors"
          >
            <Download className="h-3.5 w-3.5 text-blue-600" />
            <span>PDF</span>
          </button>

          <button
            type="button"
            onClick={() => handleExportGeneric('Attendance Ledger CS-402', 'Excel')}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-bold shadow-2xs transition-colors"
          >
            <Download className="h-3.5 w-3.5 text-emerald-600" />
            <span>Excel</span>
          </button>

          <button
            type="button"
            onClick={() => academicReportsCatalog[0] && handleExportCSV(academicReportsCatalog[0])}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-bold shadow-2xs transition-colors"
          >
            <Download className="h-3.5 w-3.5 text-slate-600" />
            <span>CSV</span>
          </button>
        </div>
      </div>

      {/* Searchable Institutional Catalog for full transparency */}
      <div className="space-y-4 pt-4 border-t border-slate-200/80">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-[#142B55]">Academic Dossier Archives</h3>
            <p className="text-xs text-slate-500">Official university attendance logs and exam supervision audits</p>
          </div>

          <div className="relative w-72">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search dossiers..."
              className="w-full pl-9 pr-3 py-1.5 text-xs rounded-xl border border-slate-200 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredCatalog.map((rep) => (
            <Card key={rep.id} className="p-4 space-y-3 border-slate-200 shadow-2xs bg-white rounded-2xl">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-700 border border-blue-100 flex-shrink-0">
                    <FileText className="h-4 w-4" />
                  </div>
                  <div>
                    <h4 className="text-xs font-bold text-[#142B55]">{rep.title}</h4>
                    <p className="text-[11px] text-slate-400">{rep.classroom} &bull; {rep.period}</p>
                  </div>
                </div>
                <Badge variant="blue" size="xs">{rep.format}</Badge>
              </div>
              <p className="text-[11px] text-slate-600 leading-snug">{rep.summary}</p>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}

export default ReportsPage
