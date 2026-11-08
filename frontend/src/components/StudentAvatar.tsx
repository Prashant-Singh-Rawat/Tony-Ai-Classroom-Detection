// frontend/src/components/StudentAvatar.tsx
// University-grade student avatar with resilient photo loading, onError handling, and deterministic initials fallback.

import React, { useState } from 'react'

interface StudentAvatarProps {
  name: string
  photoUrl?: string | null
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl'
  className?: string
  alt?: string
  showStatusDot?: boolean
  statusDotColor?: 'emerald' | 'amber' | 'slate' | 'blue'
  title?: string
}

const BG_COLORS = [
  'bg-blue-600 text-white',
  'bg-indigo-600 text-white',
  'bg-teal-600 text-white',
  'bg-emerald-600 text-white',
  'bg-slate-700 text-white',
  'bg-violet-600 text-white',
  'bg-sky-600 text-white',
  'bg-cyan-700 text-white',
]

function getDeterministicColor(str: string): string {
  let hash = 0
  for (let i = 0; i < str.length; i++) {
    hash = str.charCodeAt(i) + ((hash << 5) - hash)
  }
  const index = Math.abs(hash) % BG_COLORS.length
  return BG_COLORS[index]
}

function getInitials(name: string): string {
  if (!name || !name.trim()) return 'ST'
  const parts = name.trim().split(/\s+/)
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase()
  }
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
}

const SIZE_CLASSES = {
  xs: 'h-6 w-6 text-[9px]',
  sm: 'h-8 w-8 text-[11px]',
  md: 'h-10 w-10 text-xs',
  lg: 'h-12 w-12 text-sm',
  xl: 'h-16 w-16 text-base',
}

const DOT_SIZE = {
  xs: 'h-1.5 w-1.5',
  sm: 'h-2 w-2',
  md: 'h-2.5 w-2.5',
  lg: 'h-3 w-3',
  xl: 'h-3.5 w-3.5',
}

const DOT_COLORS = {
  emerald: 'bg-emerald-500 ring-white',
  amber: 'bg-amber-500 ring-white',
  slate: 'bg-slate-400 ring-white',
  blue: 'bg-blue-500 ring-white',
}

export const StudentAvatar: React.FC<StudentAvatarProps> = ({
  name,
  photoUrl,
  size = 'sm',
  className = '',
  alt,
  showStatusDot = false,
  statusDotColor = 'slate',
  title,
}) => {
  const [imgError, setImgError] = useState(false)
  const initials = getInitials(name)
  const colorClass = getDeterministicColor(name)
  const sizeClass = SIZE_CLASSES[size]
  const resolvedAlt = alt || `${name}'s profile photograph`
  const resolvedTitle =
    title || (photoUrl && !imgError ? `Reference photo on file: ${name}` : `Initials avatar: ${name}`)

  const hasValidPhoto = Boolean(photoUrl && photoUrl.trim() && !imgError)

  return (
    <div
      className={`relative inline-flex flex-shrink-0 items-center justify-center rounded-full overflow-hidden select-none font-bold font-mono ${sizeClass} ${className} ${
        !hasValidPhoto ? colorClass : 'bg-slate-100'
      } border border-slate-200/90 shadow-2xs`}
      title={resolvedTitle}
    >
      {hasValidPhoto ? (
        <img
          src={photoUrl!}
          alt={resolvedAlt}
          onError={() => setImgError(true)}
          className="h-full w-full object-cover"
          loading="lazy"
        />
      ) : (
        <span>{initials}</span>
      )}

      {showStatusDot && (
        <span
          className={`absolute bottom-0 right-0 rounded-full ring-2 ${DOT_SIZE[size]} ${DOT_COLORS[statusDotColor]}`}
        />
      )}
    </div>
  )
}

