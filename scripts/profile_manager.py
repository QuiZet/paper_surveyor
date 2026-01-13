#!/usr/bin/env python3
"""
Profile Manager - Create, edit, validate, and manage research profiles
"""
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import argparse
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm

console = Console()

class ProfileManager:
    def __init__(self, profiles_dir: str = "profiles"):
        self.profiles_dir = Path(profiles_dir)
        self.profiles_dir.mkdir(exist_ok=True)
        self.template_path = self.profiles_dir / "profile_template.json"
        
    def load_template(self) -> Dict:
        """Load the profile template"""
        if self.template_path.exists():
            with open(self.template_path, 'r') as f:
                return json.load(f)
        else:
            console.print("[red]Profile template not found![/red]")
            return {}
    
    def create_profile(self, profile_name: str, interactive: bool = True) -> Dict:
        """Create a new research profile"""
        template = self.load_template()
        
        if interactive:
            console.print("[bold cyan]Creating new research profile[/bold cyan]")
            
            # Basic information
            template['profile_id'] = Prompt.ask("Profile ID", default=profile_name.lower().replace(" ", "_"))
            template['name'] = Prompt.ask("Profile name", default=profile_name)
            template['description'] = Prompt.ask("Description")
            
            # Keywords
            console.print("\n[yellow]Enter primary keywords (comma-separated):[/yellow]")
            primary_keywords = Prompt.ask("Primary keywords").split(",")
            template['keywords']['primary'] = [k.strip() for k in primary_keywords]
            
            console.print("\n[yellow]Enter secondary keywords (comma-separated):[/yellow]")
            secondary_keywords = Prompt.ask("Secondary keywords").split(",")
            template['keywords']['secondary'] = [k.strip() for k in secondary_keywords]
            
            # Conferences
            console.print("\n[yellow]Select conferences of interest:[/yellow]")
            conferences = []
            for conf in ["NeurIPS", "ICML", "ICLR", "CVPR", "ACL"]:
                if Confirm.ask(f"Include {conf}?"):
                    priority = Prompt.ask(f"Priority for {conf}", choices=["high", "medium", "low"])
                    conferences.append({
                        "name": conf,
                        "priority": priority,
                        "specific_tracks": ["all"],
                        "years": [2022, 2023, 2024]
                    })
            template['conferences_of_interest'] = conferences
            
            # Thresholds
            console.print("\n[yellow]Set relevance thresholds (0.0 to 1.0):[/yellow]")
            template['thresholds']['high_relevance'] = float(Prompt.ask("High relevance threshold", default="0.8"))
            template['thresholds']['medium_relevance'] = float(Prompt.ask("Medium relevance threshold", default="0.6"))
            template['thresholds']['auto_download'] = float(Prompt.ask("Auto-download threshold", default="0.7"))
        
        # Set dates
        template['created_date'] = datetime.now().strftime("%Y-%m-%d")
        template['last_modified'] = datetime.now().strftime("%Y-%m-%d")
        
        # Save profile
        profile_path = self.profiles_dir / f"{template['profile_id']}.json"
        with open(profile_path, 'w') as f:
            json.dump(template, f, indent=2)
        
        console.print(f"[green]Profile saved to {profile_path}[/green]")
        return template
    
    def list_profiles(self) -> List[Dict]:
        """List all available profiles"""
        profiles = []
        for profile_path in self.profiles_dir.glob("*.json"):
            if profile_path.name != "profile_template.json":
                with open(profile_path, 'r') as f:
                    profile = json.load(f)
                    profiles.append(profile)
        return profiles
    
    def display_profiles(self):
        """Display all profiles in a table"""
        profiles = self.list_profiles()
        
        if not profiles:
            console.print("[yellow]No profiles found.[/yellow]")
            return
        
        table = Table(title="Research Profiles")
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Name", style="magenta")
        table.add_column("Keywords", style="green")
        table.add_column("Conferences", style="yellow")
        table.add_column("Active", style="red")
        
        for profile in profiles:
            keywords = ", ".join(profile['keywords']['primary'][:3])
            if len(profile['keywords']['primary']) > 3:
                keywords += "..."
            
            conferences = ", ".join([c['name'] for c in profile['conferences_of_interest'][:3]])
            if len(profile['conferences_of_interest']) > 3:
                conferences += "..."
            
            table.add_row(
                profile['profile_id'],
                profile['name'],
                keywords,
                conferences,
                "✓" if profile['active'] else "✗"
            )
        
        console.print(table)
    
    def edit_profile(self, profile_id: str):
        """Edit an existing profile"""
        profile_path = self.profiles_dir / f"{profile_id}.json"
        
        if not profile_path.exists():
            console.print(f"[red]Profile {profile_id} not found![/red]")
            return
        
        with open(profile_path, 'r') as f:
            profile = json.load(f)
        
        console.print(f"[cyan]Editing profile: {profile['name']}[/cyan]")
        
        # Simple edit menu
        while True:
            console.print("\n[yellow]What would you like to edit?[/yellow]")
            console.print("1. Description")
            console.print("2. Add primary keywords")
            console.print("3. Add secondary keywords")
            console.print("4. Update thresholds")
            console.print("5. Toggle active status")
            console.print("0. Save and exit")
            
            choice = Prompt.ask("Choose option", choices=["0", "1", "2", "3", "4", "5"])
            
            if choice == "0":
                break
            elif choice == "1":
                profile['description'] = Prompt.ask("New description", default=profile['description'])
            elif choice == "2":
                new_keywords = Prompt.ask("Add keywords (comma-separated)").split(",")
                profile['keywords']['primary'].extend([k.strip() for k in new_keywords])
            elif choice == "3":
                new_keywords = Prompt.ask("Add keywords (comma-separated)").split(",")
                profile['keywords']['secondary'].extend([k.strip() for k in new_keywords])
            elif choice == "4":
                profile['thresholds']['high_relevance'] = float(
                    Prompt.ask("High relevance", default=str(profile['thresholds']['high_relevance']))
                )
                profile['thresholds']['medium_relevance'] = float(
                    Prompt.ask("Medium relevance", default=str(profile['thresholds']['medium_relevance']))
                )
            elif choice == "5":
                profile['active'] = not profile['active']
                console.print(f"Profile is now {'active' if profile['active'] else 'inactive'}")
        
        # Update modified date and save
        profile['last_modified'] = datetime.now().strftime("%Y-%m-%d")
        
        with open(profile_path, 'w') as f:
            json.dump(profile, f, indent=2)
        
        console.print(f"[green]Profile {profile_id} updated![/green]")
    
    def validate_profile(self, profile_id: str) -> bool:
        """Validate a profile for completeness and correctness"""
        profile_path = self.profiles_dir / f"{profile_id}.json"
        
        if not profile_path.exists():
            console.print(f"[red]Profile {profile_id} not found![/red]")
            return False
        
        with open(profile_path, 'r') as f:
            profile = json.load(f)
        
        errors = []
        warnings = []
        
        # Check required fields
        required_fields = ['profile_id', 'name', 'description', 'keywords', 'conferences_of_interest']
        for field in required_fields:
            if field not in profile or not profile[field]:
                errors.append(f"Missing required field: {field}")
        
        # Check keywords
        if 'keywords' in profile:
            if not profile['keywords'].get('primary'):
                errors.append("No primary keywords defined")
            if len(profile['keywords'].get('primary', [])) < 3:
                warnings.append("Fewer than 3 primary keywords")
        
        # Check thresholds
        if 'thresholds' in profile:
            for key, value in profile['thresholds'].items():
                if not 0 <= value <= 1:
                    errors.append(f"Invalid threshold {key}: {value} (must be between 0 and 1)")
        
        # Check conferences
        if not profile.get('conferences_of_interest'):
            warnings.append("No conferences selected")
        
        # Display results
        if errors:
            console.print("[red]Validation errors:[/red]")
            for error in errors:
                console.print(f"  ✗ {error}")
        
        if warnings:
            console.print("[yellow]Warnings:[/yellow]")
            for warning in warnings:
                console.print(f"  ⚠ {warning}")
        
        if not errors and not warnings:
            console.print(f"[green]✓ Profile {profile_id} is valid![/green]")
        
        return len(errors) == 0

def main():
    parser = argparse.ArgumentParser(description="Research Profile Manager")
    parser.add_argument("action", choices=["create", "list", "edit", "validate"], 
                       help="Action to perform")
    parser.add_argument("--profile", "-p", help="Profile ID for edit/validate actions")
    parser.add_argument("--name", "-n", help="Name for new profile")
    
    args = parser.parse_args()
    
    manager = ProfileManager()
    
    if args.action == "create":
        name = args.name or Prompt.ask("Profile name")
        manager.create_profile(name)
    elif args.action == "list":
        manager.display_profiles()
    elif args.action == "edit":
        profile_id = args.profile or Prompt.ask("Profile ID to edit")
        manager.edit_profile(profile_id)
    elif args.action == "validate":
        if args.profile:
            manager.validate_profile(args.profile)
        else:
            # Validate all profiles
            profiles = manager.list_profiles()
            for profile in profiles:
                console.print(f"\n[cyan]Validating {profile['profile_id']}...[/cyan]")
                manager.validate_profile(profile['profile_id'])

if __name__ == "__main__":
    main()