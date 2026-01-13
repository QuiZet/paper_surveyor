#!/usr/bin/env python3
"""
Base Agent Class - Foundation for all sub-agents
"""
import logging
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import asyncio
from abc import ABC, abstractmethod

# Configure logging
logging.basicConfig(level=logging.INFO)

class BaseAgent(ABC):
    """Base class for all research paper analysis agents"""
    
    def __init__(self, name: str, config: Dict = None):
        """
        Initialize base agent
        
        Args:
            name: Agent identifier
            config: Configuration dictionary
        """
        self.name = name
        self.config = config or {}
        self.logger = logging.getLogger(f"Agent.{name}")
        self.results_dir = Path("results")
        self.papers_dir = Path("papers")
        self.data_dir = Path("data")
        self.profiles_dir = Path("profiles")
        
        # Ensure directories exist
        self.results_dir.mkdir(exist_ok=True)
        self.papers_dir.mkdir(exist_ok=True)
        
        # Track agent state
        self.state = {
            "status": "initialized",
            "start_time": None,
            "end_time": None,
            "errors": [],
            "processed_items": 0
        }
        
    @abstractmethod
    async def execute(self, input_data: Any) -> Any:
        """
        Main execution method - must be implemented by subclasses
        
        Args:
            input_data: Input data for the agent
            
        Returns:
            Processed results
        """
        pass
    
    def load_profile(self, profile_id: str) -> Dict:
        """
        Load a research profile
        
        Args:
            profile_id: Profile identifier
            
        Returns:
            Profile configuration dictionary
        """
        profile_path = self.profiles_dir / f"{profile_id}.json"
        if not profile_path.exists():
            raise FileNotFoundError(f"Profile {profile_id} not found")
            
        with open(profile_path, 'r') as f:
            return json.load(f)
    
    def save_results(self, results: Any, filename: str, profile_id: str = None):
        """
        Save results to file
        
        Args:
            results: Results to save
            filename: Output filename
            profile_id: Optional profile ID for organization
        """
        if profile_id:
            output_dir = self.results_dir / profile_id
            output_dir.mkdir(exist_ok=True)
        else:
            output_dir = self.results_dir
            
        output_path = output_dir / filename
        
        if filename.endswith('.json'):
            with open(output_path, 'w') as f:
                json.dump(results, f, indent=2, default=str)
        else:
            with open(output_path, 'w') as f:
                f.write(str(results))
                
        self.logger.info(f"Results saved to {output_path}")
    
    def update_state(self, **kwargs):
        """Update agent state"""
        self.state.update(kwargs)
        
    def log_error(self, error: str):
        """Log an error and add to state"""
        self.logger.error(error)
        self.state["errors"].append({
            "timestamp": datetime.now().isoformat(),
            "error": error
        })
    
    def get_conference_config(self, conference_name: str) -> Dict:
        """
        Get conference configuration
        
        Args:
            conference_name: Name of the conference
            
        Returns:
            Conference configuration
        """
        config_path = self.data_dir / "conference_urls.json"
        with open(config_path, 'r') as f:
            data = json.load(f)
            
        for conf in data["conferences"]:
            if conf["name"] == conference_name:
                return conf
                
        raise ValueError(f"Conference {conference_name} not found")
    
    def get_scraping_config(self, format_type: str) -> Dict:
        """
        Get scraping configuration for a format
        
        Args:
            format_type: Format type (e.g., 'aamas', 'neurips')
            
        Returns:
            Scraping configuration
        """
        config_path = self.data_dir / "conference_urls.json"
        with open(config_path, 'r') as f:
            data = json.load(f)
            
        if format_type in data.get("scraping_configs", {}):
            return data["scraping_configs"][format_type]
            
        raise ValueError(f"Scraping config for {format_type} not found")
    
    async def run(self, input_data: Any) -> Any:
        """
        Run the agent with state tracking
        
        Args:
            input_data: Input data for the agent
            
        Returns:
            Processed results
        """
        try:
            self.update_state(
                status="running",
                start_time=datetime.now().isoformat()
            )
            
            result = await self.execute(input_data)
            
            self.update_state(
                status="completed",
                end_time=datetime.now().isoformat()
            )
            
            return result
            
        except Exception as e:
            self.log_error(str(e))
            self.update_state(
                status="failed",
                end_time=datetime.now().isoformat()
            )
            raise
    
    def __str__(self):
        return f"{self.__class__.__name__}({self.name})"
    
    def __repr__(self):
        return f"{self.__class__.__name__}(name={self.name}, state={self.state['status']})"