#!/usr/bin/env python3
"""
Profile Validation System - Ensures profiles are complete and properly configured
"""
import json
from pathlib import Path
from typing import Dict, List, Tuple
import sys

class ProfileValidator:
    def __init__(self, profiles_dir: str = "profiles"):
        self.profiles_dir = Path(profiles_dir)
        self.validation_rules = self._define_validation_rules()
        
    def _define_validation_rules(self) -> Dict:
        """Define validation rules for profiles"""
        return {
            "required_fields": [
                "profile_id", "name", "description", "keywords",
                "conferences_of_interest", "thresholds", "scoring_weights"
            ],
            "field_types": {
                "profile_id": str,
                "name": str,
                "description": str,
                "active": bool,
                "keywords": dict,
                "exclusions": dict,
                "scoring_weights": dict,
                "conferences_of_interest": list,
                "thresholds": dict,
                "output_preferences": dict
            },
            "threshold_ranges": {
                "high_relevance": (0.5, 1.0),
                "medium_relevance": (0.3, 0.9),
                "low_relevance": (0.1, 0.7),
                "auto_download": (0.3, 1.0),
                "detailed_analysis": (0.4, 1.0)
            },
            "weight_sum": 1.0,  # Scoring weights should sum to 1.0
            "min_keywords": {
                "primary": 3,
                "secondary": 2
            },
            "min_conferences": 1
        }
    
    def validate_field_types(self, profile: Dict) -> List[str]:
        """Validate field types"""
        errors = []
        for field, expected_type in self.validation_rules["field_types"].items():
            if field in profile:
                if not isinstance(profile[field], expected_type):
                    errors.append(f"Field '{field}' should be {expected_type.__name__}, got {type(profile[field]).__name__}")
        return errors
    
    def validate_required_fields(self, profile: Dict) -> List[str]:
        """Check for required fields"""
        errors = []
        for field in self.validation_rules["required_fields"]:
            if field not in profile:
                errors.append(f"Missing required field: '{field}'")
            elif not profile[field]:
                errors.append(f"Required field '{field}' is empty")
        return errors
    
    def validate_thresholds(self, profile: Dict) -> Tuple[List[str], List[str]]:
        """Validate threshold values"""
        errors = []
        warnings = []
        
        if "thresholds" not in profile:
            return errors, warnings
        
        thresholds = profile["thresholds"]
        for threshold_name, (min_val, max_val) in self.validation_rules["threshold_ranges"].items():
            if threshold_name in thresholds:
                value = thresholds[threshold_name]
                if not isinstance(value, (int, float)):
                    errors.append(f"Threshold '{threshold_name}' must be numeric")
                elif not min_val <= value <= max_val:
                    warnings.append(f"Threshold '{threshold_name}' ({value}) outside recommended range [{min_val}, {max_val}]")
        
        # Check threshold ordering
        if all(k in thresholds for k in ["high_relevance", "medium_relevance", "low_relevance"]):
            if not (thresholds["high_relevance"] > thresholds["medium_relevance"] > thresholds["low_relevance"]):
                warnings.append("Thresholds should be ordered: high > medium > low")
        
        return errors, warnings
    
    def validate_scoring_weights(self, profile: Dict) -> Tuple[List[str], List[str]]:
        """Validate scoring weights"""
        errors = []
        warnings = []
        
        if "scoring_weights" not in profile:
            return errors, warnings
        
        weights = profile["scoring_weights"]
        total_weight = sum(weights.values())
        
        if abs(total_weight - self.validation_rules["weight_sum"]) > 0.01:
            warnings.append(f"Scoring weights sum to {total_weight:.2f}, should sum to {self.validation_rules['weight_sum']}")
        
        for weight_name, weight_value in weights.items():
            if not isinstance(weight_value, (int, float)):
                errors.append(f"Weight '{weight_name}' must be numeric")
            elif not 0 <= weight_value <= 1:
                errors.append(f"Weight '{weight_name}' must be between 0 and 1")
        
        return errors, warnings
    
    def validate_keywords(self, profile: Dict) -> Tuple[List[str], List[str]]:
        """Validate keywords structure and content"""
        errors = []
        warnings = []
        
        if "keywords" not in profile:
            return errors, warnings
        
        keywords = profile["keywords"]
        
        for key_type, min_count in self.validation_rules["min_keywords"].items():
            if key_type not in keywords:
                errors.append(f"Missing '{key_type}' keywords")
            elif len(keywords[key_type]) < min_count:
                warnings.append(f"Recommend at least {min_count} {key_type} keywords (found {len(keywords[key_type])})")
        
        # Check for duplicates
        if "primary" in keywords and "secondary" in keywords:
            overlap = set(keywords["primary"]) & set(keywords["secondary"])
            if overlap:
                warnings.append(f"Keywords appear in both primary and secondary: {overlap}")
        
        return errors, warnings
    
    def validate_conferences(self, profile: Dict) -> Tuple[List[str], List[str]]:
        """Validate conference configuration"""
        errors = []
        warnings = []
        
        if "conferences_of_interest" not in profile:
            return errors, warnings
        
        conferences = profile["conferences_of_interest"]
        
        if len(conferences) < self.validation_rules["min_conferences"]:
            warnings.append(f"Recommend at least {self.validation_rules['min_conferences']} conference(s)")
        
        valid_priorities = ["high", "medium", "low"]
        for conf in conferences:
            if "name" not in conf:
                errors.append("Conference entry missing 'name' field")
            if "priority" in conf and conf["priority"] not in valid_priorities:
                errors.append(f"Invalid priority '{conf.get('priority')}' for conference '{conf.get('name', 'unknown')}'")
            if "years" in conf and not isinstance(conf["years"], list):
                errors.append(f"Conference '{conf.get('name', 'unknown')}' years must be a list")
        
        return errors, warnings
    
    def validate_profile(self, profile_path: Path) -> Tuple[bool, List[str], List[str]]:
        """Validate a single profile"""
        try:
            with open(profile_path, 'r') as f:
                profile = json.load(f)
        except json.JSONDecodeError as e:
            return False, [f"Invalid JSON: {e}"], []
        except Exception as e:
            return False, [f"Error reading file: {e}"], []
        
        all_errors = []
        all_warnings = []
        
        # Run all validations
        all_errors.extend(self.validate_required_fields(profile))
        all_errors.extend(self.validate_field_types(profile))
        
        errors, warnings = self.validate_thresholds(profile)
        all_errors.extend(errors)
        all_warnings.extend(warnings)
        
        errors, warnings = self.validate_scoring_weights(profile)
        all_errors.extend(errors)
        all_warnings.extend(warnings)
        
        errors, warnings = self.validate_keywords(profile)
        all_errors.extend(errors)
        all_warnings.extend(warnings)
        
        errors, warnings = self.validate_conferences(profile)
        all_errors.extend(errors)
        all_warnings.extend(warnings)
        
        is_valid = len(all_errors) == 0
        return is_valid, all_errors, all_warnings
    
    def validate_all_profiles(self) -> Dict:
        """Validate all profiles in the directory"""
        results = {}
        
        for profile_path in self.profiles_dir.glob("*.json"):
            if profile_path.name == "profile_template.json":
                continue
            
            is_valid, errors, warnings = self.validate_profile(profile_path)
            results[profile_path.name] = {
                "valid": is_valid,
                "errors": errors,
                "warnings": warnings
            }
        
        return results
    
    def print_validation_report(self, results: Dict):
        """Print a formatted validation report"""
        print("\n" + "="*60)
        print("PROFILE VALIDATION REPORT")
        print("="*60)
        
        total_profiles = len(results)
        valid_profiles = sum(1 for r in results.values() if r["valid"])
        
        print(f"\nTotal profiles: {total_profiles}")
        print(f"Valid profiles: {valid_profiles}")
        print(f"Invalid profiles: {total_profiles - valid_profiles}")
        
        for profile_name, result in results.items():
            print(f"\n{'='*40}")
            print(f"Profile: {profile_name}")
            print(f"Status: {'✓ VALID' if result['valid'] else '✗ INVALID'}")
            
            if result["errors"]:
                print("\nErrors:")
                for error in result["errors"]:
                    print(f"  ✗ {error}")
            
            if result["warnings"]:
                print("\nWarnings:")
                for warning in result["warnings"]:
                    print(f"  ⚠ {warning}")
            
            if not result["errors"] and not result["warnings"]:
                print("  No issues found")
        
        print(f"\n{'='*60}")
        return valid_profiles == total_profiles

def main():
    validator = ProfileValidator()
    
    if len(sys.argv) > 1:
        # Validate specific profile
        profile_path = Path(sys.argv[1])
        is_valid, errors, warnings = validator.validate_profile(profile_path)
        
        print(f"\nValidating: {profile_path.name}")
        print(f"Status: {'✓ VALID' if is_valid else '✗ INVALID'}")
        
        if errors:
            print("\nErrors:")
            for error in errors:
                print(f"  ✗ {error}")
        
        if warnings:
            print("\nWarnings:")
            for warning in warnings:
                print(f"  ⚠ {warning}")
        
        sys.exit(0 if is_valid else 1)
    else:
        # Validate all profiles
        results = validator.validate_all_profiles()
        all_valid = validator.print_validation_report(results)
        sys.exit(0 if all_valid else 1)

if __name__ == "__main__":
    main()