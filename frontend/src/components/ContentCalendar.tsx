import React, { useState } from 'react';
import {
  format,
  addMonths,
  subMonths,
  startOfWeek,
  endOfWeek,
  startOfMonth,
  endOfMonth,
  eachDayOfInterval,
  isSameMonth,
  isSameDay,
  isToday,
  parseISO
} from 'date-fns';
import { ScheduledPost } from '../types';
import { ChevronLeft, ChevronRight, Calendar as CalendarIcon, Clock, Plus } from 'lucide-react';

interface ContentCalendarProps {
  posts: ScheduledPost[];
  selectedPostId?: string | null;
  onSelectPost?: (post: ScheduledPost) => void;
  onScheduleDate?: (date: Date) => void;
}

const ContentCalendar: React.FC<ContentCalendarProps> = ({
  posts,
  selectedPostId,
  onSelectPost,
  onScheduleDate
}) => {
  const [currentMonth, setCurrentMonth] = useState(new Date());

  const monthStart = startOfMonth(currentMonth);
  const monthEnd = endOfMonth(monthStart);
  const calendarStart = startOfWeek(monthStart);
  const calendarEnd = endOfWeek(monthEnd);

  const days = eachDayOfInterval({ start: calendarStart, end: calendarEnd });

  const getPlatformStyle = (platform: string) => {
    switch (platform.toLowerCase()) {
      case 'youtube':
        return 'bg-red-950/60 text-red-300 border-red-500/40 hover:bg-red-900/60';
      case 'tiktok':
        return 'bg-cyan-950/60 text-cyan-300 border-cyan-500/40 hover:bg-cyan-900/60';
      case 'twitter':
        return 'bg-sky-950/60 text-sky-300 border-sky-500/40 hover:bg-sky-900/60';
      default:
        return 'bg-gray-800 text-gray-300 border-gray-700 hover:bg-gray-700';
    }
  };

  const getPlatformBadge = (platform: string) => {
    switch (platform.toLowerCase()) {
      case 'youtube':
        return 'YT';
      case 'tiktok':
        return 'TT';
      case 'twitter':
        return 'X';
      default:
        return platform.slice(0, 2).toUpperCase();
    }
  };

  const parsePostDate = (post: ScheduledPost): Date | null => {
    const raw = post.scheduled_at || post.scheduledTime;
    if (!raw) return null;
    try {
      return typeof raw === 'string' ? parseISO(raw) : new Date(raw);
    } catch {
      return null;
    }
  };

  return (
    <div className="bg-gray-850 rounded-xl p-5 shadow-xl border border-gray-700">
      {/* Calendar Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-3">
          <CalendarIcon className="w-5 h-5 text-blue-400" />
          <h2 className="text-xl font-bold text-white">
            {format(currentMonth, 'MMMM yyyy')}
          </h2>
        </div>
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setCurrentMonth(new Date())}
            className="px-3 py-1.5 text-xs font-medium text-gray-300 bg-gray-800 hover:bg-gray-700 border border-gray-700 rounded-lg transition-colors"
          >
            Today
          </button>
          <div className="flex items-center space-x-1 bg-gray-800 border border-gray-700 rounded-lg p-0.5">
            <button
              onClick={() => setCurrentMonth(subMonths(currentMonth, 1))}
              className="p-1.5 text-gray-400 hover:text-white hover:bg-gray-700 rounded-md transition-colors"
              title="Previous Month"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              onClick={() => setCurrentMonth(addMonths(currentMonth, 1))}
              className="p-1.5 text-gray-400 hover:text-white hover:bg-gray-700 rounded-md transition-colors"
              title="Next Month"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Weekdays Header */}
      <div className="grid grid-cols-7 gap-2 mb-2 text-center">
        {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((d) => (
          <div key={d} className="text-xs font-semibold text-gray-400 uppercase tracking-wider py-1">
            {d}
          </div>
        ))}
      </div>

      {/* Calendar Grid */}
      <div className="grid grid-cols-7 gap-2">
        {days.map((day) => {
          const isCurrentMonthDay = isSameMonth(day, currentMonth);
          const isTodayDay = isToday(day);

          const dayPosts = posts.filter((p) => {
            const pDate = parsePostDate(p);
            return pDate && isSameDay(pDate, day);
          });

          return (
            <div
              key={day.toISOString()}
              onClick={() => onScheduleDate && onScheduleDate(day)}
              className={`min-h-[110px] rounded-lg p-2 border transition-all flex flex-col justify-between group ${
                isCurrentMonthDay
                  ? 'bg-gray-900/90 border-gray-750 hover:border-gray-600'
                  : 'bg-gray-900/40 border-gray-800/60 opacity-40'
              } ${isTodayDay ? 'ring-2 ring-blue-500/80 border-transparent bg-blue-950/10' : ''}`}
            >
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <span
                    className={`text-xs font-semibold rounded-full w-5 h-5 flex items-center justify-center ${
                      isTodayDay
                        ? 'bg-blue-600 text-white'
                        : isCurrentMonthDay
                        ? 'text-gray-300'
                        : 'text-gray-500'
                    }`}
                  >
                    {format(day, 'd')}
                  </span>
                  {onScheduleDate && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onScheduleDate(day);
                      }}
                      className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-blue-400 p-0.5 rounded transition-all"
                      title="Schedule on this date"
                    >
                      <Plus className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>

                {/* Scheduled Posts Pills */}
                <div className="space-y-1 overflow-y-auto max-h-[85px] scrollbar-none">
                  {dayPosts.map((post) => {
                    const postDate = parsePostDate(post);
                    const isSelected = selectedPostId === post.id;
                    const styleClass = getPlatformStyle(post.platform as string);
                    const badge = getPlatformBadge(post.platform as string);

                    return (
                      <div
                        key={post.id}
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectPost && onSelectPost(post);
                        }}
                        className={`px-1.5 py-1 rounded text-[11px] border cursor-pointer truncate transition-all flex items-center space-x-1 ${styleClass} ${
                          isSelected ? 'ring-2 ring-white shadow-lg' : ''
                        }`}
                        title={`${post.platform.toUpperCase()} - ${post.project_prompt || 'Post'} (${postDate ? format(postDate, 'h:mm a') : ''})`}
                      >
                        <span className="font-bold text-[9px] uppercase px-1 py-0.2 bg-black/40 rounded">
                          {badge}
                        </span>
                        {postDate && (
                          <span className="opacity-80 text-[10px]">
                            {format(postDate, 'h:mma')}
                          </span>
                        )}
                        <span className="truncate flex-1 font-medium">
                          {post.project_prompt || 'Video Post'}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {dayPosts.length === 0 && (
                <div className="text-[10px] text-gray-600 italic px-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  + Add post
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ContentCalendar;
