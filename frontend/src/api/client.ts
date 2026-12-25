import axios from 'axios';
import { Project, ScheduledPost, PlatformAccount, Platform, AnalyticsOverview } from '../types';

const api = axios.create({
  baseURL: '/api'
});

export const createProject = (data: { prompt: string; style: string; target_platforms: string[]; target_duration?: number }) => 
  api.post<Project>('/projects/', data);

export const listProjects = () => 
  api.get<{ total: number; items: Project[] }>('/projects/');

export const getProject = (id: string) => 
  api.get<Project>(`/projects/${id}`);

export const updateProject = (id: string, data: Partial<Project>) => 
  api.patch<Project>(`/projects/${id}`, data);

export const deleteProject = (id: string) => 
  api.delete(`/projects/${id}`);

// Generation endpoints
export const generateScript = (projectId: string) => 
  api.post('/generate/script', { project_id: projectId });

export const generateAudio = (projectId: string, voiceId?: string) => 
  api.post('/generate/audio', { project_id: projectId, voice_id: voiceId });

export const runFullPipeline = (projectId: string, voiceId?: string) => 
  api.post<{ status: string; project_id: string; script?: string; audio_path?: string; video_path?: string }>(
    '/generate/pipeline', 
    { project_id: projectId, voice_id: voiceId }
  );

export const listVoices = () => 
  api.get<{ voice_id: string; name: string; description: string }[]>('/generate/voices');

// Scheduling endpoints
export const schedulePost = (data: { project_id: string; platform: string; scheduled_at: string }) => 
  api.post<ScheduledPost>('/schedule/', data);

export const getScheduledPosts = () => 
  api.get<ScheduledPost[]>('/schedule/');

export const getCalendarData = (startDate?: string, endDate?: string) => 
  api.get('/schedule/calendar', { params: { ...(startDate ? { start_date: startDate } : {}), ...(endDate ? { end_date: endDate } : {}) } });

export const reschedulePost = (id: string, scheduledAt: string) => 
  api.patch<ScheduledPost>(`/schedule/${id}`, { scheduled_at: scheduledAt });

export const cancelPost = (id: string) => 
  api.delete(`/schedule/${id}`);

// Publishing endpoints
export const publishNow = (projectId: string, platform: string) => 
  api.post(`/publish/${projectId}/${platform}`);

export const getPublishStatus = (postId: string) => 
  api.get(`/publish/status/${postId}`);

export const retryPublish = (postId: string) => 
  api.post(`/publish/retry/${postId}`);

// Platform OAuth & Connection endpoints
export const listPlatforms = () => 
  api.get<PlatformAccount[]>('/platforms/');

export const connectPlatform = (platform: string, accountName: string) => 
  api.post<PlatformAccount>(`/platforms/${platform}/connect`, { account_name: accountName });

export const getAuthUrl = (platform: Platform | string) => 
  api.get<{ url: string }>(`/platforms/${platform}/auth`);

export const disconnectPlatform = (platform: Platform | string, accountId?: string) => 
  accountId 
    ? api.delete(`/platforms/${platform}/${accountId}`)
    : api.delete(`/platforms/${platform}`);

// Analytics
export const getOverview = () => 
  api.get<AnalyticsOverview>('/analytics/overview');

export const getProjectStats = (id: string) => 
  api.get(`/analytics/projects/${id}/stats`);

export const getPublishingHistory = () => 
  api.get('/analytics/publishing-history');

export default api;
