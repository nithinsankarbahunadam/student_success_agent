"""
CLI main entry point for Student Success CoPilot.

Provides an interactive command-line interface for interacting with the
multi-agent system.
"""

import click
import asyncio
import json
from typing import Optional

from src.system import create_system
from src.models import WeeklyGoals, Constraints
from src.observability import setup_logger, get_logger

# Set up logging
setup_logger()
logger = get_logger(__name__)


@click.group()
def cli():
    """Student Success CoPilot - Multi-Agent Study & Wellness Coach CLI."""
    pass


@cli.command()
@click.option("--student-id", required=True, help="Student identifier")
@click.option("--term", default="default", help="Term/semester")
@click.option("--week-number", default=1, type=int, help="Week number")
def plan_week(student_id: str, term: str, week_number: int):
    """Plan a week interactively."""
    click.echo(f"Planning week for student: {student_id}")
    
    # Prompt for courses
    click.echo("\nEnter courses (one per line, empty line to finish):")
    courses = []
    while True:
        course_name = click.prompt("Course name", default="", show_default=False)
        if not course_name:
            break
        credits = click.prompt("Credits", type=int, default=3)
        courses.append({"name": course_name, "credits": credits})
    
    # Prompt for deadlines
    click.echo("\nEnter deadlines (one per line, empty line to finish):")
    deadlines = []
    while True:
        course = click.prompt("Course", default="", show_default=False)
        if not course:
            break
        due_date = click.prompt("Due date (YYYY-MM-DD)", default="")
        deadline_type = click.prompt("Type (exam/assignment/project)", default="assignment")
        deadlines.append({
            "course": course,
            "date": due_date,
            "type": deadline_type,
        })
    
    # Prompt for constraints
    click.echo("\nEnter constraints:")
    available_hours = click.prompt("Available hours per week", type=int, default=40)
    max_hours_per_day = click.prompt("Max hours per day", type=int, default=8)
    
    # Create models
    goals = WeeklyGoals(courses=courses, deadlines=deadlines)
    constraints = Constraints(
        available_hours_per_week=available_hours,
        max_hours_per_day=max_hours_per_day,
    )
    
    # Run planning
    async def run_planning():
        coordinator = create_system()
        payload = {
            "goals": goals.dict(),
            "constraints": constraints.dict(),
            "term": term,
            "week_number": week_number,
        }
        
        result = await coordinator.run_mission(
            student_id=student_id,
            mission="plan_week",
            payload=payload,
            term=term,
            week_number=week_number,
        )
        
        # Display results
        click.echo("\n" + "="*60)
        click.echo("WEEKLY PLAN")
        click.echo("="*60)
        
        if result.get("success"):
            plan = result.get("plan", {})
            click.echo(f"\nWeek: {plan.get('week_start')} to {plan.get('week_end')}")
            click.echo(f"Total hours: {plan.get('total_hours', 0):.1f}")
            
            tasks = result.get("tasks", [])
            click.echo(f"\nTasks created: {len(tasks)}")
            for task in tasks[:10]:  # Show first 10
                click.echo(f"  - {task.get('description', 'N/A')} ({task.get('course', 'N/A')})")
                click.echo(f"    Priority: {task.get('priority')}, Hours: {task.get('estimated_hours', 0)}")
            
            wellness = result.get("wellness")
            if wellness:
                click.echo(f"\nWellness Review:")
                click.echo(f"  Risk level: {wellness.get('risk_level', 'N/A')}")
                click.echo(f"  Overloaded: {wellness.get('is_overloaded', False)}")
                if wellness.get("recommendations"):
                    click.echo("  Recommendations:")
                    for rec in wellness.get("recommendations", [])[:3]:
                        click.echo(f"    - {rec}")
        else:
            click.echo(f"Error: {result.get('error', 'Unknown error')}")
    
    asyncio.run(run_planning())


@cli.command()
@click.option("--student-id", required=True, help="Student identifier")
def list_tasks(student_id: str):
    """List tasks for a student."""
    async def run_list():
        coordinator = create_system()
        result = await coordinator.run_mission(
            student_id=student_id,
            mission="get_tasks",
            payload={"filters": {}},
        )
        
        if result.get("success"):
            tasks = result.get("tasks", [])
            click.echo(f"\nTasks for {student_id}: {len(tasks)}")
            for task in tasks:
                click.echo(f"  - [{task.get('status')}] {task.get('description')}")
                click.echo(f"    Course: {task.get('course', 'N/A')}, Priority: {task.get('priority')}")
        else:
            click.echo(f"Error: {result.get('error')}")
    
    asyncio.run(run_list())


if __name__ == "__main__":
    cli()
