export type ProjectStatus = 'draft' | 'scripting' | 'generating_audio' | 'fetching_media' | 'assembling' | 'formatting' | 'ready' | 'published' | 'failed' | 'generating';
export type PostStatus = 'draft' | 'scheduled' | 'published' | 'failed' | 'queued';
export type Platform = 'youtube' | 'tiktok' | 'twitter';

export interface Project {
  id: string;
  prompt?: string;
  topic?: string;
  style: string;
  status: ProjectStatus;
  createdAt?: string;
  created_at?: string;
  script?: string;
  audio_path?: string;
  video_path?: string;
  videoUrl?: string;
  platforms?: Platform[];
  target_platforms?: (Platform | string)[];
  metadata?: {
    segments?: Array<{ text: string; duration_seconds: number; keywords: string[] }>;
    platform_metadata?: {
      youtube?: { title: string; description: string; tags: string[] };
      tiktok?: { caption: string; hashtags: string[] };
      twitter?: { tweet_text: string; hashtags: string[] };
    };
    [key: string]: any;
  };
  error_message?: string;
}

export interface ScheduledPost {
  id: string;
  projectId?: string;
  project_id?: string;
  platform: Platform | string;
  status: PostStatus | string;
  scheduledTime?: string;
  scheduled_at?: string;
  project_prompt?: string;
}

export interface PlatformAccount {
  id?: string;
  platform: Platform | string;
  connected?: boolean;
  is_active?: boolean;
  oauth_connected?: boolean;
  auth_mode?: 'oauth' | 'tag_only' | string;
  accountName?: string;
  account_name?: string;
  tokenExpiry?: string;
}

export interface GenerationStatus {
  status: 'idle' | 'generating_script' | 'generating_audio' | 'generating_video' | 'completed' | 'failed';
  progress: number;
  message: string;
}

export interface CalendarDay {
  date: string;
  posts: ScheduledPost[];
}

export interface AnalyticsOverview {
  totalProjects: number;
  published: number;
  scheduled: number;
  failed: number;
}
