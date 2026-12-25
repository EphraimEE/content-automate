"""Tests for health, project CRUD, and schedule endpoints."""

import pytest

@pytest.mark.asyncio
async def test_health_check(client):
    """Test health check returns ok."""
    response = await client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"

@pytest.mark.asyncio
async def test_project_crud(client):
    """Test creating, reading, updating, and deleting a project."""
    # 1. Create project
    create_payload = {
        "prompt": "5 Productivity Tips for Developers",
        "style": "educational",
        "target_platforms": ["youtube", "tiktok"]
    }
    response = await client.post("/api/projects/", json=create_payload)
    assert response.status_code == 201
    project = response.json()
    project_id = project["id"]
    assert project["prompt"] == create_payload["prompt"]
    assert project["status"] == "draft"

    # 2. Get project by ID
    response = await client.get(f"/api/projects/{project_id}")
    assert response.status_code == 200
    assert response.json()["id"] == project_id

    # 3. List projects
    response = await client.get("/api/projects/")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert any(p["id"] == project_id for p in data["items"])

    # 4. Update project
    update_payload = {"script": "Line 1: Plan your day. Line 2: Focus on one task."}
    response = await client.patch(f"/api/projects/{project_id}", json=update_payload)
    assert response.status_code == 200
    assert response.json()["script"] == update_payload["script"]

    # 5. Delete project
    response = await client.delete(f"/api/projects/{project_id}")
    assert response.status_code == 204

    # 6. Verify 404 after deletion
    response = await client.get(f"/api/projects/{project_id}")
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_schedule_endpoints(client):
    """Test scheduling content and retrieving calendar view."""
    # Create a project first
    create_payload = {
        "prompt": "Morning routine video",
        "style": "storytelling",
        "target_platforms": ["youtube"]
    }
    proj_resp = await client.post("/api/projects/", json=create_payload)
    project_id = proj_resp.json()["id"]

    # Schedule a post
    schedule_payload = {
        "project_id": project_id,
        "platform": "youtube",
        "scheduled_at": "2026-10-10T14:00:00Z"
    }
    sched_resp = await client.post("/api/schedule/", json=schedule_payload)
    assert sched_resp.status_code == 201
    post = sched_resp.json()
    post_id = post["id"]
    assert post["status"] == "queued"
    assert post["platform"] == "youtube"

    # List schedule
    list_resp = await client.get("/api/schedule/")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # Reschedule post
    resched_payload = {"scheduled_at": "2026-10-11T16:00:00Z"}
    patch_resp = await client.patch(f"/api/schedule/{post_id}", json=resched_payload)
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "queued"

    # Cancel post
    del_resp = await client.delete(f"/api/schedule/{post_id}")
    assert del_resp.status_code == 204
