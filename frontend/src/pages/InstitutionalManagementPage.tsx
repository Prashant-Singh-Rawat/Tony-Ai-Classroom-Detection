// frontend/src/pages/InstitutionalManagementPage.tsx
// University Administrator Institutional Management Console
import React, { useState, useEffect } from 'react'
import {
  Building2,
  School,
  BookMarked,
  Plus,
  ShieldCheck,
  CheckCircle2,
  UserCog,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/api\/?$/, '')

export const InstitutionalManagementPage: React.FC = () => {
  const { token } = useAuth()
  const [activeTab, setActiveTab] = useState<'faculty' | 'invigilators' | 'departments' | 'courses' | 'classrooms'>('faculty')

  const [facultyList, setFacultyList] = useState<any[]>([])
  const [invigilatorList, setInvigilatorList] = useState<any[]>([])
  const [departmentList, setDepartmentList] = useState<any[]>([])
  const [courseList, setCourseList] = useState<any[]>([])
  const [subjectList, setSubjectList] = useState<any[]>([])
  const [classroomList, setClassroomList] = useState<any[]>([])
  const [loading, setLoading] = useState<boolean>(true)

  // Modals state
  const [isFacultyModalOpen, setIsFacultyModalOpen] = useState(false)
  const [isClassroomModalOpen, setIsClassroomModalOpen] = useState(false)

  // Faculty form
  const [facId, setFacId] = useState('')
  const [facName, setFacName] = useState('')
  const [facEmail, setFacEmail] = useState('')
  const [facDept, setFacDept] = useState('Computer Science and Engineering')
  const [facDesignation, setFacDesignation] = useState('Assistant Professor')

  // Classroom form
  const [roomNum, setRoomNum] = useState('')
  const [roomName, setRoomName] = useState('')
  const [roomCap, setRoomCap] = useState(60)
  const [roomType, setRoomType] = useState('LECTURE_HALL')

  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const fetchData = async () => {
    setLoading(true)
    try {
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {}
      const [facRes, invRes, deptRes, crsRes, subRes, rmRes] = await Promise.all([
        fetch(`${BACKEND_URL}/api/university/faculty`, { headers }),
        fetch(`${BACKEND_URL}/api/university/invigilators`, { headers }),
        fetch(`${BACKEND_URL}/api/university/departments`, { headers }),
        fetch(`${BACKEND_URL}/api/university/courses`, { headers }),
        fetch(`${BACKEND_URL}/api/university/subjects`, { headers }),
        fetch(`${BACKEND_URL}/api/university/classrooms`, { headers }),
      ])

      if (facRes.ok) setFacultyList(await facRes.json())
      if (invRes.ok) setInvigilatorList(await invRes.json())
      if (deptRes.ok) setDepartmentList(await deptRes.json())
      if (crsRes.ok) setCourseList(await crsRes.json())
      if (subRes.ok) setSubjectList(await subRes.json())
      if (rmRes.ok) setClassroomList(await rmRes.json())
    } catch (e) {
      console.error('Error fetching university data:', e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [token])

  const handleCreateFaculty = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const resp = await fetch(`${BACKEND_URL}/api/university/faculty`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          faculty_id: facId,
          name: facName,
          email: facEmail,
          department: facDept,
          designation: facDesignation,
        }),
      })
      if (resp.ok) {
        setSuccessMsg(`Faculty member ${facName} (${facId}) provisioned successfully!`)
        setIsFacultyModalOpen(false)
        setFacId('')
        setFacName('')
        setFacEmail('')
        fetchData()
        setTimeout(() => setSuccessMsg(null), 3000)
      }
    } catch (e) {}
  }

  const handleCreateClassroom = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const resp = await fetch(`${BACKEND_URL}/api/university/classrooms`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          room_number: roomNum,
          name: roomName,
          capacity: Number(roomCap),
          room_type: roomType,
        }),
      })
      if (resp.ok) {
        setSuccessMsg(`Classroom ${roomNum} registered successfully!`)
        setIsClassroomModalOpen(false)
        setRoomNum('')
        setRoomName('')
        fetchData()
        setTimeout(() => setSuccessMsg(null), 3000)
      }
    } catch (e) {}
  }

  return (
    <div className="space-y-6">
      {/* Title & Stats Banner */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 md:p-8 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-semibold text-blue-800">
              <Building2 className="h-3.5 w-3.5 text-blue-600" />
              <span>Campus Infrastructure &amp; Governance</span>
            </div>
            <h1 className="text-2xl font-extrabold text-[#0F2744] mt-2 tracking-tight">
              Institutional Structure Management
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              Configure academic departments, curriculum modules, classrooms, and faculty profiles
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setIsFacultyModalOpen(true)}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold transition-all shadow-xs"
            >
              <Plus className="h-4 w-4" />
              <span>Add Faculty</span>
            </button>
            <button
              onClick={() => setIsClassroomModalOpen(true)}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-bold transition-all"
            >
              <Plus className="h-4 w-4" />
              <span>Add Classroom</span>
            </button>
          </div>
        </div>

        {successMsg && (
          <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2 animate-in fade-in">
            <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 gap-2 overflow-x-auto text-xs font-bold">
        {[
          { id: 'faculty', label: `Faculty (${facultyList.length})`, icon: UserCog },
          { id: 'invigilators', label: `Invigilators (${invigilatorList.length})`, icon: ShieldCheck },
          { id: 'departments', label: `Departments (${departmentList.length})`, icon: Building2 },
          { id: 'courses', label: `Courses & Subjects (${subjectList.length})`, icon: BookMarked },
          { id: 'classrooms', label: `Classrooms (${classroomList.length})`, icon: School },
        ].map((tab) => {
          const Icon = tab.icon
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`flex items-center gap-2 px-4 py-3 border-b-2 font-bold transition-colors whitespace-nowrap ${
                activeTab === tab.id
                  ? 'border-[#0F2744] text-[#0F2744]'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{tab.label}</span>
            </button>
          )
        })}
      </div>

      {/* Tab Panels */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        {/* 1. Faculty Panel */}
        {activeTab === 'faculty' && (
          <div className="divide-y divide-slate-100">
            <div className="p-4 bg-slate-50/50 flex items-center justify-between text-xs font-bold text-slate-600 uppercase tracking-wider text-[10px]">
              <span>Faculty Directory</span>
              <span>Total: {facultyList.length}</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 font-bold uppercase text-[10px]">
                  <tr>
                    <th className="px-6 py-3">Faculty ID</th>
                    <th className="px-6 py-3">Name</th>
                    <th className="px-6 py-3">Department</th>
                    <th className="px-6 py-3">Designation</th>
                    <th className="px-6 py-3">Email</th>
                    <th className="px-6 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                  {facultyList.map((f) => (
                    <tr key={f.id} className="hover:bg-slate-50/80">
                      <td className="px-6 py-3.5 font-mono font-bold text-blue-700">{f.faculty_id}</td>
                      <td className="px-6 py-3.5 font-bold text-slate-900">{f.name}</td>
                      <td className="px-6 py-3.5">{f.department}</td>
                      <td className="px-6 py-3.5">{f.designation}</td>
                      <td className="px-6 py-3.5 font-mono text-slate-500">{f.email}</td>
                      <td className="px-6 py-3.5">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                          Active
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 2. Invigilators Panel */}
        {activeTab === 'invigilators' && (
          <div className="divide-y divide-slate-100">
            <div className="p-4 bg-slate-50/50 flex items-center justify-between text-xs font-bold text-slate-600 uppercase tracking-wider text-[10px]">
              <span>Invigilator Directory</span>
              <span>Total: {invigilatorList.length}</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 font-bold uppercase text-[10px]">
                  <tr>
                    <th className="px-6 py-3">Invigilator ID</th>
                    <th className="px-6 py-3">Name</th>
                    <th className="px-6 py-3">Department</th>
                    <th className="px-6 py-3">Designation</th>
                    <th className="px-6 py-3">Email</th>
                    <th className="px-6 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                  {invigilatorList.map((inv) => (
                    <tr key={inv.id} className="hover:bg-slate-50/80">
                      <td className="px-6 py-3.5 font-mono font-bold text-purple-700">{inv.invigilator_id}</td>
                      <td className="px-6 py-3.5 font-bold text-slate-900">{inv.name}</td>
                      <td className="px-6 py-3.5">{inv.department}</td>
                      <td className="px-6 py-3.5">{inv.designation}</td>
                      <td className="px-6 py-3.5 font-mono text-slate-500">{inv.email}</td>
                      <td className="px-6 py-3.5">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                          Active
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 3. Classrooms Panel */}
        {activeTab === 'classrooms' && (
          <div className="p-6 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {classroomList.map((rm) => (
              <div key={rm.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-extrabold text-[#0F2744] bg-white border border-slate-200 px-2 py-0.5 rounded-lg">
                    {rm.room_number}
                  </span>
                  <span className="flex items-center gap-1 text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                    CAM Online
                  </span>
                </div>
                <h4 className="text-sm font-bold text-slate-900">{rm.name}</h4>
                <div className="pt-2 border-t border-slate-200/60 text-xs text-slate-500 space-y-1">
                  <div>Building: <strong className="text-slate-700">{rm.building}</strong></div>
                  <div>Capacity: <strong className="text-slate-700">{rm.capacity} seats</strong></div>
                  <div>Type: <strong className="text-slate-700">{rm.room_type}</strong></div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* 4. Departments Panel */}
        {activeTab === 'departments' && (
          <div className="p-6 grid grid-cols-1 md:grid-cols-3 gap-4">
            {departmentList.map((dept) => (
              <div key={dept.id} className="p-5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                <span className="font-mono text-xs font-bold text-blue-700 bg-blue-100/70 px-2 py-0.5 rounded">
                  {dept.code}
                </span>
                <h4 className="text-sm font-bold text-slate-900 mt-1">{dept.name}</h4>
                <div className="pt-3 border-t border-slate-200/60 text-xs text-slate-500 space-y-1">
                  <div>HOD: <strong className="text-slate-700">{dept.head_of_department}</strong></div>
                  <div>Office: <strong className="text-slate-700">{dept.office_location}</strong></div>
                  <div>Email: <strong className="text-slate-700">{dept.contact_email}</strong></div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* 5. Courses & Subjects Panel */}
        {activeTab === 'courses' && (
          <div className="p-6 space-y-6">
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">Academic Degree Programs</h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {courseList.map((crs) => (
                  <div key={crs.id} className="p-4 rounded-xl border border-slate-200 bg-white">
                    <span className="font-mono text-xs font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">{crs.code}</span>
                    <h5 className="font-bold text-sm text-slate-900 mt-2">{crs.name}</h5>
                    <div className="text-xs text-slate-500 mt-1">{crs.duration_years} Years • {crs.degree_type}</div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">Curriculum Subjects</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {subjectList.map((sub) => (
                  <div key={sub.id} className="p-5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-blue-700 bg-blue-100/70 px-2 py-0.5 rounded">
                        {sub.code}
                      </span>
                      <span className="text-xs font-semibold text-slate-500">{sub.credits} Credits</span>
                    </div>
                    <h4 className="text-sm font-bold text-slate-900">{sub.name}</h4>
                    <p className="text-xs text-slate-500 line-clamp-2">{sub.syllabus_summary}</p>
                    <div className="pt-2 border-t border-slate-200/60 text-xs text-slate-600 flex justify-between">
                      <span>Semester: <strong>{sub.semester}</strong></span>
                      <span className="text-emerald-700 font-semibold">Curriculum Approved</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {loading && (
        <div className="p-4 text-center text-xs text-slate-400">Loading university institutional data...</div>
      )}

      {/* Modal: Add Faculty */}
      {isFacultyModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-2xl bg-white shadow-xl border border-slate-200 p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-sm text-slate-900">Provision Faculty Member</h3>
              <button onClick={() => setIsFacultyModalOpen(false)}><X className="h-4 w-4 text-slate-400" /></button>
            </div>
            <form onSubmit={handleCreateFaculty} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Faculty ID</label>
                <input
                  type="text"
                  required
                  value={facId}
                  onChange={(e) => setFacId(e.target.value)}
                  placeholder="e.g. FAC-003"
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={facName}
                  onChange={(e) => setFacName(e.target.value)}
                  placeholder="e.g. Dr. Jane Foster"
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Institutional Email</label>
                <input
                  type="email"
                  required
                  value={facEmail}
                  onChange={(e) => setFacEmail(e.target.value)}
                  placeholder="e.g. j.foster@classvision.edu"
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
                <input
                  type="text"
                  value={facDept}
                  onChange={(e) => setFacDept(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Designation</label>
                <input
                  type="text"
                  value={facDesignation}
                  onChange={(e) => setFacDesignation(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsFacultyModalOpen(false)} className="px-3 py-1.5 text-xs text-slate-600">Cancel</button>
                <button type="submit" className="px-4 py-1.5 text-xs font-bold text-white bg-blue-600 rounded-lg">Save Faculty</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal: Add Classroom */}
      {isClassroomModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-2xl bg-white shadow-xl border border-slate-200 p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-sm text-slate-900">Register Classroom</h3>
              <button onClick={() => setIsClassroomModalOpen(false)}><X className="h-4 w-4 text-slate-400" /></button>
            </div>
            <form onSubmit={handleCreateClassroom} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Room Number</label>
                <input
                  type="text"
                  required
                  value={roomNum}
                  onChange={(e) => setRoomNum(e.target.value)}
                  placeholder="e.g. CS-103"
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Room Name</label>
                <input
                  type="text"
                  value={roomName}
                  onChange={(e) => setRoomName(e.target.value)}
                  placeholder="e.g. Cloud Computing Lab"
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Capacity</label>
                <input
                  type="number"
                  value={roomCap}
                  onChange={(e) => setRoomCap(Number(e.target.value))}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Room Type</label>
                <select
                  value={roomType}
                  onChange={(e) => setRoomType(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                >
                  <option value="LECTURE_HALL">Lecture Hall</option>
                  <option value="COMPUTER_LAB">Computer Lab</option>
                  <option value="EXAMINATION_HALL">Examination Hall</option>
                  <option value="SEMINAR_HALL">Seminar Hall</option>
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsClassroomModalOpen(false)} className="px-3 py-1.5 text-xs text-slate-600">Cancel</button>
                <button type="submit" className="px-4 py-1.5 text-xs font-bold text-white bg-blue-600 rounded-lg">Register Room</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default InstitutionalManagementPage
