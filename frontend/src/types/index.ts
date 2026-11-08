// Shared TypeScript interfaces for ClassVision AI Dashboard

export type HandRaiseClass = 'hand_raised' | 'hand_not_raised' | 'ambiguous'

export interface Keypoint {
  name: string
  x: number
  y: number
  confidence: number
}

export interface BoundingBox {
  id: string
  personId: number
  classId: 0 | 1 | 2
  className: HandRaiseClass
  confidence: number
  x: number // percentage 0-100
  y: number
  w: number
  h: number
  width?: number
  height?: number
  handRaised?: boolean
  status?: string
  keypoints?: Keypoint[]
  activityLabel?: string
  activityConfidence?: number
  activityDurationSeconds?: number
  activityEvidence?: string
  statusColor?: 'GREEN' | 'RED' | 'ORANGE' | 'BLUE' | 'YELLOW'
  detectedObjects?: string[]
  zoneClassification?: string
  studentName?: string
  rollNo?: string
  verificationStatus?: 'VERIFIED' | 'NOT_IDENTIFIED' | 'FACE_MATCH_CONFIRMED' | 'CONFIRMING_IDENTITY' | 'IDENTITY_NOT_VERIFIED' | 'QR_VERIFIED' | 'TEACHER_VERIFIED' | string
  isPresent?: boolean
  recognitionConfidence?: number
  faceDetected?: boolean
  verificationMethod?: string
}

export interface BiometricConsentStatus {
  student_id: string
  name: string
  roll_no: string
  consent_status: 'GRANTED' | 'REVOKED' | 'NOT_ENROLLED'
  granted_at?: string | null
  revoked_at?: string | null
  active_templates_count: number
  active_angles: string[]
  alternative_method: string
}

export interface FaceTemplateItem {
  id: string
  angle: string
  version: number
  model_name: string
  quality_score: number
  is_active: boolean
  embedding_hash: string
  created_at?: string | null
}

export interface FaceRescanHistoryItem {
  id: string
  angle: string
  similarity_with_previous: number
  quality_score: number
  approved_by: string
  reason: string
  created_at?: string | null
}

export interface FaceRecognitionStats {
  total_enrolled_students: number
  biometric_consent_granted: number
  active_face_templates: number
  face_detector_model: string
  face_recognizer_model: string
  hardware_engine: string
  default_cosine_threshold: number
  default_min_margin: number
  min_confirmation_frames: number
}

export interface DetectedObjectBox {
  id: string
  className: string // "cell phone", "laptop", "book"
  label: string     // "PHONE DETECTED", "POSSIBLE PHONE — REVIEW REQUIRED"
  confidence: number
  x: number         // percentage 0-100
  y: number
  w: number
  h: number
  x_px?: number
  y_px?: number
  w_px?: number
  h_px?: number
  associatedTrackId?: string
  statusColor?: 'RED' | 'ORANGE' | 'BLUE'
  timestamp?: string
}

export interface SessionInfo {
  sessionId: string
  title: string
  courseCode: string
  date: string
  startTime: string
  durationMinutes: number
  classroom: string
  instructor: string
  status: 'active' | 'completed' | 'scheduled'
  totalStudents: number
  activeHandRaises: number
  totalHandRaiseEvents: number
  averageEngagement: number // percentage
  privacyProtected: boolean
  instructorRoiPolygon?: number[][] | null
  zoneFilteringEnabled?: boolean
}

export interface MetricCardData {
  label: string
  value: string | number
  change?: string
  trend?: 'up' | 'down' | 'neutral'
  badge?: string
  description?: string
}

export interface DashboardSummary {
  currentSession: SessionInfo | null
  stats: {
    totalPeopleDetected: number
    activeHandRaises: number
    handRaisePercentage: number
    engagementScore: number
    activeCameras: number
    privacyModeActive: boolean
    systemMode: 'demo' | 'live'
  }
  recentSessions: SessionInfo[]
  activityTimeline: Array<{
    time: string
    handRaises: number
    attentiveStudents: number
    ambiguousCount: number
  }>
  isDemoData: true
}

export interface AnalyticsData {
  timeSeries: Array<{
    minute: number
    timestamp: string
    handRaises: number
    attentionIndex: number
    questionsLogged: number
  }>
  activityDistribution: Array<{
    name: string
    count: number
    percentage: number
    color: string
  }>
  classroomComparison: Array<{
    classroom: string
    avgStudents: number
    avgHandRaises: number
    participationRate: number
  }>
  hourlyTrends: Array<{
    timeBlock: string
    avgParticipation: number
  }>
  isDemoData: true
}

export interface TranscriptItem {
  id: string
  speaker: string
  timestamp: string
  text: string
  relatedGesture?: 'hand_raised' | 'question_asked'
}

export interface OcrNoteItem {
  id: string
  timestamp: string
  boardRegion: 'left_blackboard' | 'center_projector' | 'right_whiteboard'
  detectedText: string
  tags: string[]
}

export interface LectureIntelligenceData {
  sessionId: string
  topic: string
  keyConcepts: string[]
  executiveSummary: string[]
  transcript: TranscriptItem[]
  boardNotes: OcrNoteItem[]
  questionMoments: Array<{
    timestamp: string
    studentId: string
    promptOrQuestion: string
    answered: boolean
  }>
  isDemoData: true
}

export interface RagSource {
  title: string
  sourceType: 'transcript' | 'slide_ocr' | 'syllabus'
  timestamp?: string
  pageOrSlide?: number
  snippet: string
}

export interface RagResponse {
  query: string
  answer: string
  confidence: number
  sources: RagSource[]
  isPlaceholder: true
  isDemoData: true
}

export interface ReportItem {
  id: string
  sessionId: string
  title: string
  generatedDate: string
  fileSize: string
  format: 'PDF' | 'CSV' | 'JSON'
  metricsSummary: {
    duration: string
    students: number
    handRaises: number
    handRaiseRate: string
  }
  isDemoData: true
}

export interface ModelQualityReport {
  status: 'NO_MODEL_TRAINED'
  modelCheckpoint: 'None (Phase 0.8 UI baseline)'
  evaluationDataset: 'None (Collection starts post 12 October 2026)'
  plannedMetrics: string[]
  privacyGuarantees: string[]
}

export interface SystemStatus {
  backendConnected: boolean
  useDemoData: boolean
  dataRoot: string
  privacyMode: string
  retentionDays: number
  cameraSource: string
  modelStatus: string
  buildVersion: string
}

export interface ModelStatusData {
  modelCheckpointsCount: number
  activeCheckpoint: string
  trainingStatus: 'NOT CONNECTED' | 'NOT_STARTED'
  kaggleGestureDataset: {
    totalImages: number
    trainImages: number
    testImages: number
    classes: number
    semanticsVerified: boolean
    disclaimer: string
  }
  realClassroomDataset: {
    collectedVideos: number
    extractedFrames: number
    annotationsCount: number
    targetPlan: string
  }
  evaluationMetrics: {
    precision: string
    recall: string
    f1Score: string
    map50: string
    status: 'NOT CONNECTED'
  }
  verifiedTests: {
    passed: number
    total: number
    status: string
  }
}

export interface SettingsData {
  camera: {
    source: string
    resolution: string
    frameRate: number
    hardwareConnected: boolean
  }
  privacy: {
    faceBlurringActive: boolean
    storageRoot: string
    retentionDays: number
    storeRawVideo: boolean
    oneDriveWarningAcknowledged: boolean
  }
  aiModules: {
    visionInference: string
    whisperTranscription: string
    easyOcr: string
    ragAssistant: string
  }
  system: {
    version: string
    demoModeActive: boolean
    offlineOnly: boolean
  }
}

// Autonomous Multi-Agent Engineering System Interfaces
export type AgentRoleType =
  | 'project_manager'
  | 'software_architect'
  | 'frontend_developer'
  | 'backend_developer'
  | 'aiml_engineer'
  | 'dataset_manager'
  | 'debugging_agent'
  | 'testing_qa'
  | 'code_review_security'
  | 'documentation'
  | 'devops_environment'
  | 'supervisor'

export type AgentStatusType =
  | 'IDLE'
  | 'PLANNING'
  | 'EXECUTING'
  | 'WAITING_APPROVAL'
  | 'TESTING'
  | 'DEBUGGING'
  | 'REVIEWING'
  | 'COMPLETED'
  | 'ERROR'

export type TaskStateType =
  | 'PENDING'
  | 'PLANNING'
  | 'IN_PROGRESS'
  | 'WAITING'
  | 'BLOCKED'
  | 'TESTING'
  | 'REVIEWING'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED'

export type TaskPriorityType = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'

export interface AgentInfoData {
  agentId: string
  name: string
  role: AgentRoleType
  responsibility: string
  status: AgentStatusType
  currentTaskId?: string | null
  lastActivity: string
  successCount: number
  failureCount: number
  capabilities: string[]
  permissionLevel: 'READ_ONLY' | 'SAFE_WRITE' | 'APPROVAL_REQUIRED'
}

export interface TaskPlanStepData {
  stepIndex: number
  title: string
  assignedAgent: AgentRoleType
  dependencies: number[]
  status: TaskStateType
  acceptanceCriteria: string
  resultSummary?: string | null
}

export interface AgentTaskData {
  taskId: string
  title: string
  description: string
  priority: TaskPriorityType
  status: TaskStateType
  assignedAgents: string[]
  dependencies: string[]
  acceptanceCriteria: string[]
  plan: TaskPlanStepData[]
  progress: number
  resultSummary?: string | null
  createdAt: string
  updatedAt: string
  completedAt?: string | null
}

export interface AgentMessageData {
  messageId: string
  taskId?: string | null
  senderAgent: string
  receiverAgent: string
  messageType: string
  content: Record<string, any>
  status: string
  timestamp: string
}

export interface ApprovalRequestData {
  approvalId: string
  taskId: string
  agentId: string
  actionType: string
  description: string
  details: Record<string, any>
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED'
  reviewedBy?: string | null
  reviewComment?: string | null
  createdAt: string
  reviewedAt?: string | null
}

export interface DebuggingRecordData {
  id: number
  taskId: string
  errorMessage: string
  errorSeverity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
  stackTrace?: string | null
  rootCause?: string | null
  affectedFiles: string[]
  fixDescription?: string | null
  repairAttempt: number
  maxAttempts: number
  testsExecuted: string[]
  status: string
  createdAt: string
  resolvedAt?: string | null
}

export interface ProjectHealthData {
  backendStatus: string
  frontendStatus: string
  databaseStatus: string
  aiModelStatus: string
  datasetStatus: string
  latestTestRun: Record<string, any>
  systemMemory: Record<string, any>
  activeAgentCount: number
  pendingApprovalsCount: number
}

export type ObservablePostureType =
  | 'BOTH_ARMS_RAISED'
  | 'LEFT_ARM_RAISED'
  | 'RIGHT_ARM_RAISED'
  | 'ARMS_NOT_RAISED'
  | 'NEEDS_REVIEW'

export interface PoseKeypointData {
  index: number
  name: string
  x: number
  y: number
  confidence: number
  visible: boolean
  xPct: number
  yPct: number
}

export interface ArmPostureGeometryData {
  elbowAngleDeg?: number | null
  elevationPx?: number | null
  wristAboveShoulder: boolean
  armRaised: boolean
  confidence: number
}

export interface PoseGeometryData {
  leftArm: ArmPostureGeometryData
  rightArm: ArmPostureGeometryData
  shoulderDistancePx?: number | null
  upperBodyVisible: boolean
  occludedKeypoints: string[]
}

export interface PersonPoseDetectionData {
  id: string
  confidence: number
  bbox: {
    id: string
    className: string
    confidence: number
    x: number
    y: number
    width: number
    height: number
    x1: number
    y1: number
    x2: number
    y2: number
  }
  posture: ObservablePostureType
  postureReason: string
  keypoints: PoseKeypointData[]
  geometry: PoseGeometryData
}

export interface PoseDetectionResponseData {
  totalPersons: number
  imageWidth: number
  imageHeight: number
  processingTimeMs: number
  processingFps: number
  modelName: string
  modelStatus: string
  inferenceDevice: string
  postureCounts: Record<string, number>
  persons: PersonPoseDetectionData[]
  dataSource: string
  status: string
  isDemoData: boolean
}

export interface PoseStatusResponseData {
  module: string
  submodule: string
  modelName: string
  activeCheckpoint: string
  status: string
  readyForInference: boolean
  inferenceDevice: string
  cudaAvailable: boolean
  supportedKeypointsCount: number
  cocoKeypointOrder: string[]
  postureClasses: string[]
  memoryUsage: Record<string, number>
  provenance: string
  privacyMode: string
}

// Phase 2.2: Temporal Hand-Raising & Tracking Types
export type HandRaisingStateType = 'NOT_RAISED' | 'RAISING' | 'RAISED' | 'LOWERING' | 'NEEDS_REVIEW'
export type HandSideType = 'LEFT_HAND' | 'RIGHT_HAND' | 'BOTH_HANDS' | 'NONE' | 'UNKNOWN'

export interface TrackedPersonData {
  trackId: string
  state: HandRaisingStateType
  handSide: HandSideType
  confidence: number
  bbox: {
    id: string
    className: string
    confidence: number
    x: number
    y: number
    width: number
    height: number
  }
  keypoints: PoseKeypointData[]
  geometry?: PoseGeometryData
  framesInCurrentState: number
  totalFramesTracked: number
  missingFramesCount: number
  isOccluded: boolean
  activeEventId?: string | null
  lastUpdatedTimestamp: number
}

export interface HandRaiseEventData {
  id?: number
  eventId: string
  sessionId: string
  trackId: string
  handSide: HandSideType
  state: string
  zoneClassification?: 'STUDENT_ZONE' | 'INSTRUCTOR_ZONE' | 'NEEDS_REVIEW' | 'NOT_CONFIGURED'
  startTimestampSeconds: number
  endTimestampSeconds?: number | null
  durationSeconds: number
  startFrame: number
  endFrame?: number | null
  frameCount: number
  maxConfidence: number
  avgConfidence: number
  evidence: Record<string, any>
  dataSource: string
  createdAt?: string
}

export interface TrackingEventStatisticsData {
  sessionId?: string | null
  totalEvents: number
  completedEvents: number
  activeEvents: number
  leftHandCount: number
  rightHandCount: number
  bothHandsCount: number
  avgDurationSeconds: number
  maxDurationSeconds: number
  totalDurationSeconds: number
  needsReviewCount: number
  cooldownPeriodSeconds: number
  studentZoneEvents?: number
  instructorZoneEvents?: number
  uncertainEvents?: number
  zoneFilteringEnabled?: boolean
}

export interface TrackingSummaryData {
  sessionId: string
  timestampSeconds: number
  activeTracksCount: number
  activeHandRaisesCount: number
  statesSummary: Record<string, number>
  tracks: TrackedPersonData[]
  activeEvents: HandRaiseEventData[]
  dataSource: string
}

// ---------------------------------------------------------------------------
// Phase 2.3 Classroom Activity Analytics Types
// ---------------------------------------------------------------------------

export interface ParticipationTimeBucketData {
  bucketIndex: number
  startTimeSeconds: number
  endTimeSeconds: number
  label: string
  eventCount: number
  leftHandCount: number
  rightHandCount: number
  bothHandsCount: number
  activeTracksCount: number
}

export interface TrackParticipationSummaryData {
  trackId: string
  eventCount: number
  totalDurationSeconds: number
  avgDurationSeconds: number
  leftHandCount: number
  rightHandCount: number
  bothHandsCount: number
  firstSeenSeconds?: number | null
  lastSeenSeconds?: number | null
}

export interface EventTypeDistributionData {
  leftHandPct: number
  rightHandPct: number
  bothHandsPct: number
  unknownPct: number
}

export interface SessionActivityAnalyticsData {
  sessionId: string
  title: string
  courseCode?: string | null
  date?: string | null
  startTime?: string | null
  durationMinutes?: number | null
  totalObservedPeoplePeak: number
  uniqueAnonymousTracksObserved: number
  totalHandRaisingEvents: number
  completedEventsCount: number
  activeEventsCount: number
  leftHandEvents: number
  rightHandEvents: number
  bothHandEvents: number
  averageEventDurationSeconds: number
  maxEventDurationSeconds: number
  totalEventDurationSeconds: number
  observableParticipationEvents: number
  eventTypeDistribution: EventTypeDistributionData
  activityDistribution?: ActivityDistributionSummaryData | null
  mostFrequentlyObservedTrack?: string | null
  leastFrequentlyObservedTrack?: string | null
  peakParticipationInterval?: string | null
  intervalSeconds: number
  timeline: ParticipationTimeBucketData[]
  trackSummaries: TrackParticipationSummaryData[]
  dataSource: string
  isDemoData: boolean
  privacyDisclaimer: string
}

export interface SessionComparisonSummaryData {
  metric: string
  sessionAValue: any
  sessionBValue: any
  difference?: string | null
  interpretation: string
}

export interface SessionComparisonResponseData {
  sessionA: SessionActivityAnalyticsData
  sessionB: SessionActivityAnalyticsData
  comparisons: SessionComparisonSummaryData[]
  generatedAt: string
}

export interface ActivityDistributionSummaryData {
  sessionId: string
  totalTrackedPersons: number
  totalActivityEvents: number
  activityCounts: Record<string, number>
  activityPercentages: Record<string, number>
  avgDurations: Record<string, number>
  disclaimer: string
}

export interface AnalyticsSessionSummaryData {
  sessionId: string
  title: string
  isDemo: boolean
  dataSource: string
  totalEvents: number
  leftHandCount: number
  rightHandCount: number
  bothHandsCount: number
  avgDurationSeconds: number
}



// ---------------------------------------------------------------------------
// AI Lecture Notes & Video-to-Notes Types (Real AI Pipeline)
// ---------------------------------------------------------------------------

export interface TranscriptSegment {
  start: number
  end: number
  text: string
  confidence?: number
}

export interface FrameAnalysis {
  frame_index: number
  timestamp_s: number
  timestamp_formatted: string
  text_content: string
  topic: string
  concepts: string[]
  frame_description: string
}

// Legacy alias
export type OcrFrameResult = FrameAnalysis

export interface TopicItem {
  id: string
  title: string
  description: string
  start_time: number
  end_time: number
  start_formatted: string
  end_formatted: string
  subtopics: string[]
  window_indices?: number[]
}

export interface StudyNotesSections {
  lecture_title: string
  subject?: string
  topic?: string
  video_filename?: string
  processing_date?: string
  source_info?: Record<string, any>
  subject_classification?: string
  introduction?: string
  learning_objectives?: string[]
  chapters?: Array<{
    chapter_number: number
    title: string
    academic_narrative: string
    core_definitions?: Array<{ term: string; definition: string }>
    technical_mechanics?: string
    concrete_examples?: Array<{ context: string; walkthrough: string }>
    applications?: string[]
    advantages?: string[]
    limitations?: string[]
    related_concepts?: string[]
  }>
  main_topics: string[]
  detailed_topic_explanations: Array<{
    title: string
    explanation: string
    key_points?: string[]
  }>
  subtopics: Array<{
    name: string
    parent_topic?: string
    details: string
  }>
  important_definitions: Array<{
    term: string
    academic_definition?: string
    plain_language_explanation?: string
    example?: string
    definition?: string
  }>
  important_concepts: Array<{
    concept: string
    description: string
  }>
  mathematical_formulas?: Array<{
    name: string
    equation_latex: string
    equation_plain: string
    context: string
    variable_definitions?: Array<{ variable: string; meaning: string; domain?: string }>
    step_by_step_calculation?: {
      problem_statement: string
      steps: string[]
      final_result: string
    }
  }>
  algorithms_and_procedures?: Array<{
    name: string
    purpose: string
    input_specification: string
    output_specification: string
    step_by_step_procedure: string[]
    pseudocode: string
    time_complexity: string
    space_complexity: string
  }>
  comparison_tables?: Array<{
    dimension: string
    columns: string[]
    rows: Array<Record<string, string>>
    key_takeaway: string
  }>
  examples: Array<{
    title: string
    description: string
  }>
  examples_and_case_studies?: Array<{
    case_title: string
    problem_setting: string
    solution_steps: string[]
    outcome_analysis: string
    is_additional_learning_example?: boolean
  }>
  diagrams_and_visual_explanations?: Array<{
    title: string
    caption: string
    diagram_type: string
    mermaid_code?: string
    ascii_diagram?: string
    description: string
  }>
  formulas_and_equations: Array<{
    name: string
    equation: string
    notes?: string
  }>
  important_points: string[]
  key_takeaways: string[]
  examination_preparation?: {
    two_mark_questions?: Array<{ question: string; model_answer: string; key_terms_expected: string[] }>
    five_mark_questions?: Array<{ question: string; structure: string[]; model_answer: string }>
    ten_mark_questions?: Array<{ question: string; comprehensive_rubric: string[]; model_answer: string }>
    numerical_problems?: Array<{
      problem_statement: string
      given_parameters: Record<string, any>
      step_by_step_solution: string[]
      final_numerical_answer: string
    }>
    multiple_choice_questions?: Array<{
      question: string
      options: string[]
      correct_option_index: number
      explanation: string
    }>
  }
  quick_revision?: {
    core_rules?: string[]
    formulas_summary?: Array<{ name: string; formula: string }>
    mastery_checklist?: string[]
  }
  quick_revision_notes: string[]
  important_qa: Array<{
    question: string
    answer: string
  }>
  notes_markdown?: string
}

export interface SummaryOptions {
  complete_summary: string
  short_summary: string
  topic_wise_summary: Array<{
    topic: string
    summary: string
  }>
  quick_revision_sheet: string[]
}

export interface MCQItem {
  question: string
  options: string[]
  correct_index: number
  explanation?: string
}

export interface QuestionsOutput {
  short_answer: Array<{ question: string; answer: string }>
  descriptive: Array<{ question: string; answer: string }>
  mcq: MCQItem[]
}

export interface VideoMetadata {
  filename: string
  file_size_bytes?: number
  file_size_formatted?: string
  duration_seconds?: number
  duration_formatted?: string
  width?: number
  height?: number
  resolution?: string
  fps?: number
  total_frames?: number
  has_audio?: boolean
  audio_sample_rate?: number
  audio_channels?: number
}

export interface LectureJobStatus {
  job_id: string
  session_id: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  stage_index: number
  stage_name: string
  progress_pct: number
  stage_message: string
  error_message?: string | null
  created_at: string
  updated_at: string
}

export interface LectureJobResults {
  job_id: string
  session_id: string
  status: string
  filename?: string
  metadata: VideoMetadata
  has_speech?: boolean
  has_visual_content?: boolean
  content_sufficiency?: 'SUFFICIENT' | 'PARTIAL' | 'INSUFFICIENT'
  transcript_language?: string
  transcript_full_text?: string
  transcript_segments?: TranscriptSegment[]
  frame_analyses?: FrameAnalysis[]
  topics?: TopicItem[]
  notes?: StudyNotesSections
  summaries?: SummaryOptions
  questions?: QuestionsOutput
  pdf_available?: boolean
  pdf_filename?: string
  pdf_download_url?: string
  pdf_preview_url?: string
  docx_available?: boolean
  docx_filename?: string
  docx_download_url?: string
  notes_markdown?: string
  is_sample_note?: boolean
  transparency_label?: string
  transparency_note?: string
  processing_time_seconds?: number
}

// ---------------------------------------------------------------------------
// Student Dataset & Verified Attendance Types
// ---------------------------------------------------------------------------

export interface StudentDatasetItem {
  student_name: string
  roll_no: string
  folder_name: string
  anonymous_id: string
  split: string
  total_images: number
  total_videos: number
  status: string
}

export interface StudentPhotoAnnotation {
  anonymous_id: string
  folder_name: string
  raw_file_name: string
  processed_file_name: string
  processed_path: string
  split: string
  orientation_label: 'FRONT' | 'LEFT' | 'RIGHT' | 'UNVERIFIED'
  estimated_yaw_score?: number
}

export interface AttendanceRosterItem {
  student_id: string
  name: string
  roll_no: string
  class_name: string
  department?: string
  semester?: string
  section?: string
  email?: string | null
  photo_url?: string | null
  photo_left_url?: string | null
  photo_right_url?: string | null
  is_active?: boolean
  registration_method?: string
  is_present: boolean
  verification_status:
    | 'VERIFIED'
    | 'NOT_VERIFIED'
    | 'MANUAL_OVERRIDE'
    | 'ASSOCIATION_REQUIRES_TEACHER_REVIEW'
    | 'WAITING_FOR_CAMERA_ASSOCIATION'
    | string
  verification_method?: 'FACE' | 'QR' | 'TEACHER' | string
  recognition_confidence?: number
  camera_tracking_status: 'TRACKED' | 'UNCERTAIN' | 'NOT_IN_FRAME' | string
  anonymous_track_id?: string | null
  hand_raise_count: number
  hand_raise_duration_sec: number
  left_turns_count: number
  right_turns_count: number
  head_down_count: number
  phone_detection_count: number
  tracking_interruption_count: number
}

export interface ActiveTracksResponse {
  session_id: string
  active_tracks_count: number
  active_tracks: string[]
  assigned_tracks: Record<string, { student_id: string; name: string; roll_no: string }>
  unassigned_tracks: string[]
  camera_linked_count?: number
}

export interface PhotoQualityResponse {
  passed: boolean
  feedback_label?: string
  brightness: number
  brightness_status: 'OPTIMAL' | 'TOO_DARK' | 'TOO_BRIGHT'
  brightness_message: string
  blur_score: number
  blur_status: 'SHARP' | 'BLURRY'
  blur_message: string
  face_detected: boolean
  is_centered: boolean
  face_box?: {
    x: number
    y: number
    w: number
    h: number
    coverage_pct: number
  } | null
  message: string
}

export interface StudentCaptureRegisterData {
  name: string
  roll_no: string
  reg_no?: string
  class_name?: string
  section?: string
  department?: string
  semester?: string
  email?: string
  biometric_consent?: boolean
  photo_base64: string
  photo_left_base64?: string
  photo_right_base64?: string
  session_id?: string
  link_track_id?: string
  mark_present?: boolean
  notes?: string
  update_if_exists?: boolean
}

export interface StudentProfileData {
  id: string
  name: string
  roll_no: string
  class_name: string
  section: string
  department: string
  semester: string
  email?: string | null
  photo_url?: string | null
  photo_left_url?: string | null
  photo_right_url?: string | null
  is_active: boolean
  registration_method?: string
  notes?: string | null
  created_at?: string
  attendance_stats?: {
    total_sessions: number
    attended_sessions: number
    attendance_pct: number
  }
}

export interface QRCredentialResponse {
  credential_id: string
  student_id: string
  name: string
  roll_no: string
  token: string
  status: string
  created_at?: string
  last_scanned_at?: string
  qr_image_data_url: string
  qr_image_url: string
}

export interface QRVerifyResponse {
  status: string
  student_id: string
  name: string
  roll_no: string
  class_name: string
  department: string
  session_id: string
  is_present: boolean
  verification_status: string
  camera_tracking_status: string
  anonymous_track_id: string | null
  display_status: string
  timestamp: string
  message: string
}

export interface StudentAuditLogItem {
  id: number
  action: string
  updated_fields: string[]
  previous_values: Record<string, any>
  new_values: Record<string, any>
  update_method: string
  authorized_operator: string
  timestamp: string
}

export interface StudentAuditLogsResponse {
  student_id: string
  total_logs: number
  audit_trail: StudentAuditLogItem[]
}

export interface SessionAttendanceSummary {
  session_id: string
  total_students: number
  present_count: number
  verified_count: number
  roster: AttendanceRosterItem[]
}

export interface LectureHistoryItem {
  job_id: string
  session_id: string
  filename: string
  title: string
  duration: string
  duration_seconds: number
  status: string
  created_at: string | null
  has_notes: boolean
  pdf_url: string | null
}

export interface LectureHistoryResponse {
  total: number
  jobs: LectureHistoryItem[]
}

// ---------------------------------------------------------------------------
// Student Dataset & Verified Attendance Types
// ---------------------------------------------------------------------------

export interface StudentDatasetItem {
  student_name: string
  roll_no: string
  folder_name: string
  anonymous_id: string
  split: string
  total_images: number
  total_videos: number
  status: string
}

export interface StudentPhotoAnnotation {
  anonymous_id: string
  folder_name: string
  raw_file_name: string
  processed_file_name: string
  processed_path: string
  split: string
  orientation_label: 'FRONT' | 'LEFT' | 'RIGHT' | 'UNVERIFIED'
  estimated_yaw_score?: number
}

export interface AttendanceRosterItem {
  student_id: string
  name: string
  roll_no: string
  class_name: string
  department?: string
  semester?: string
  section?: string
  email?: string | null
  photo_url?: string | null
  photo_left_url?: string | null
  photo_right_url?: string | null
  is_active?: boolean
  registration_method?: string
  is_present: boolean
  verification_status:
    | 'VERIFIED'
    | 'NOT_VERIFIED'
    | 'MANUAL_OVERRIDE'
    | 'ASSOCIATION_REQUIRES_TEACHER_REVIEW'
    | 'WAITING_FOR_CAMERA_ASSOCIATION'
    | string
  verification_method?: 'FACE' | 'QR' | 'TEACHER' | string
  recognition_confidence?: number
  camera_tracking_status: 'TRACKED' | 'UNCERTAIN' | 'NOT_IN_FRAME' | string
  anonymous_track_id?: string | null
  hand_raise_count: number
  hand_raise_duration_sec: number
  left_turns_count: number
  right_turns_count: number
  head_down_count: number
  phone_detection_count: number
  tracking_interruption_count: number
}

export interface ActiveTracksResponse {
  session_id: string
  active_tracks_count: number
  active_tracks: string[]
  assigned_tracks: Record<string, { student_id: string; name: string; roll_no: string }>
  unassigned_tracks: string[]
  camera_linked_count?: number
}

export interface PhotoQualityResponse {
  passed: boolean
  feedback_label?: string
  brightness: number
  brightness_status: 'OPTIMAL' | 'TOO_DARK' | 'TOO_BRIGHT'
  brightness_message: string
  blur_score: number
  blur_status: 'SHARP' | 'BLURRY'
  blur_message: string
  face_detected: boolean
  is_centered: boolean
  face_box?: {
    x: number
    y: number
    w: number
    h: number
    coverage_pct: number
  } | null
  message: string
}

export interface StudentCaptureRegisterData {
  name: string
  roll_no: string
  reg_no?: string
  class_name?: string
  section?: string
  department?: string
  semester?: string
  email?: string
  biometric_consent?: boolean
  photo_base64: string
  photo_left_base64?: string
  photo_right_base64?: string
  session_id?: string
  link_track_id?: string
  mark_present?: boolean
  notes?: string
  update_if_exists?: boolean
}

export interface StudentProfileData {
  id: string
  name: string
  roll_no: string
  class_name: string
  section: string
  department: string
  semester: string
  email?: string | null
  photo_url?: string | null
  photo_left_url?: string | null
  photo_right_url?: string | null
  is_active: boolean
  registration_method?: string
  notes?: string | null
  created_at?: string
  attendance_stats?: {
    total_sessions: number
    attended_sessions: number
    attendance_pct: number
  }
}

export interface QRCredentialResponse {
  credential_id: string
  student_id: string
  name: string
  roll_no: string
  token: string
  status: string
  created_at?: string
  last_scanned_at?: string
  qr_image_data_url: string
  qr_image_url: string
}

export interface QRVerifyResponse {
  status: string
  student_id: string
  name: string
  roll_no: string
  class_name: string
  department: string
  session_id: string
  is_present: boolean
  verification_status: string
  camera_tracking_status: string
  anonymous_track_id: string | null
  display_status: string
  timestamp: string
  message: string
}

export interface StudentAuditLogItem {
  id: number
  action: string
  updated_fields: string[]
  previous_values: Record<string, any>
  new_values: Record<string, any>
  update_method: string
  authorized_operator: string
  timestamp: string
}

export interface StudentAuditLogsResponse {
  student_id: string
  total_logs: number
  audit_trail: StudentAuditLogItem[]
}

export interface SessionAttendanceSummary {
  session_id: string
  total_students: number
  present_count: number
  verified_count: number
  roster: AttendanceRosterItem[]
}

export interface LectureHistoryItem {
  job_id: string
  session_id: string
  filename: string
  title: string
  duration: string
  duration_seconds: number
  status: string
  created_at: string | null
  has_notes: boolean
  pdf_url: string | null
}

export interface LectureHistoryResponse {
  total: number
  jobs: LectureHistoryItem[]
}
