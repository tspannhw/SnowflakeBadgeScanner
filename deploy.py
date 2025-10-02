#!/usr/bin/env python3
"""
Deployment script for Snowflake Native Badge Scanner App
Handles packaging, deployment, and testing of the native application
"""
import os
import sys
import json
import zipfile
import argparse
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime
import snowflake.connector
from snowflake.connector import DictCursor

class SnowflakeNativeAppDeployer:
    """Deploy Badge Scanner as Snowflake Native App"""
    
    def __init__(self, connection_params):
        self.connection_params = connection_params
        self.connection = None
        self.app_name = "BADGE_SCANNER"
        self.package_name = f"{self.app_name}_PACKAGE"
        
    def connect(self):
        """Connect to Snowflake"""
        try:
            self.connection = snowflake.connector.connect(**self.connection_params)
            print("✅ Connected to Snowflake")
            return True
        except Exception as e:
            print(f"❌ Failed to connect to Snowflake: {str(e)}")
            return False
    
    def create_application_package(self):
        """Create application package in Snowflake"""
        try:
            cursor = self.connection.cursor()
            
            # Create application package
            cursor.execute(f"""
                CREATE APPLICATION PACKAGE IF NOT EXISTS {self.package_name}
                COMMENT = 'Badge Scanner Native Application Package'
            """)
            
            print(f"✅ Created application package: {self.package_name}")
            return True
        except Exception as e:
            print(f"❌ Failed to create application package: {str(e)}")
            return False
    
    def create_stage_and_upload(self, local_app_dir):
        """Create stage and upload application files"""
        try:
            cursor = self.connection.cursor()
            
            # Create stage for app files
            cursor.execute(f"""
                CREATE STAGE IF NOT EXISTS {self.package_name}.app_stage
                DIRECTORY = (ENABLE = TRUE)
                COMMENT = 'Stage for Badge Scanner app files'
            """)
            
            # Upload files using PUT command
            app_files = [
                ('manifest.yml', 'manifest.yml'),
                ('scripts/setup.sql', 'scripts/setup.sql'),
                ('scripts/dependencies.sql', 'scripts/dependencies.sql'),
                ('scripts/register_warehouse.sql', 'scripts/register_warehouse.sql'),
                ('streamlit/badge_scanner_app.py', 'streamlit/badge_scanner_app.py')
            ]
            
            for local_file, stage_path in app_files:
                local_path = Path(local_app_dir) / local_file
                if local_path.exists():
                    # Upload file to stage
                    put_command = f"PUT file://{local_path.absolute()} @{self.package_name}.app_stage/{stage_path} AUTO_COMPRESS=FALSE OVERWRITE=TRUE"
                    cursor.execute(put_command)
                    print(f"✅ Uploaded {local_file}")
                else:
                    print(f"⚠️  File not found: {local_file}")
            
            return True
        except Exception as e:
            print(f"❌ Failed to upload files: {str(e)}")
            return False
    
    def create_application_version(self, version="1.0.0"):
        """Create application version from uploaded files"""
        try:
            cursor = self.connection.cursor()
            
            # Create version
            cursor.execute(f"""
                ALTER APPLICATION PACKAGE {self.package_name}
                ADD VERSION {version} USING '@{self.package_name}.app_stage/'
            """)
            
            print(f"✅ Created application version: {version}")
            return True
        except Exception as e:
            print(f"❌ Failed to create application version: {str(e)}")
            return False
    
    def create_application_instance(self, instance_name=None, warehouse_name="COMPUTE_WH"):
        """Create application instance for testing"""
        if not instance_name:
            instance_name = f"{self.app_name}_INSTANCE"
        
        try:
            cursor = self.connection.cursor()
            
            # Create application instance
            cursor.execute(f"""
                CREATE APPLICATION IF NOT EXISTS {instance_name}
                FROM APPLICATION PACKAGE {self.package_name}
                USING '@{self.package_name}.app_stage/'
            """)
            
            # Grant warehouse usage
            cursor.execute(f"""
                GRANT USAGE ON WAREHOUSE {warehouse_name} TO APPLICATION {instance_name}
            """)
            
            print(f"✅ Created application instance: {instance_name}")
            return True
        except Exception as e:
            print(f"❌ Failed to create application instance: {str(e)}")
            return False
    
    def test_application(self, instance_name=None):
        """Test the deployed application"""
        if not instance_name:
            instance_name = f"{self.app_name}_INSTANCE"
        
        try:
            cursor = self.connection.cursor(DictCursor)
            
            # Test basic functionality
            test_queries = [
                f"SHOW SCHEMAS IN APPLICATION {instance_name}",
                f"SHOW TABLES IN SCHEMA {instance_name}.APP_SCHEMA",
                f"SHOW FUNCTIONS IN SCHEMA {instance_name}.APP_SCHEMA",
                f"SHOW PROCEDURES IN SCHEMA {instance_name}.APP_SCHEMA"
            ]
            
            for query in test_queries:
                try:
                    cursor.execute(query)
                    results = cursor.fetchall()
                    print(f"✅ Test query passed: {query.split()[-1]}")
                except Exception as e:
                    print(f"⚠️  Test query failed: {query} - {str(e)}")
            
            # Test package availability check
            cursor.execute(f"""
                SELECT {instance_name}.APP_SCHEMA.CHECK_PYTHON_PACKAGES() as package_info
            """)
            
            package_info = cursor.fetchone()
            if package_info:
                print("✅ Python packages check completed")
                print(f"   Package info: {package_info['PACKAGE_INFO']}")
            
            return True
        except Exception as e:
            print(f"❌ Application testing failed: {str(e)}")
            return False
    
    def cleanup_deployment(self, instance_name=None, keep_package=False):
        """Clean up deployment artifacts"""
        if not instance_name:
            instance_name = f"{self.app_name}_INSTANCE"
        
        try:
            cursor = self.connection.cursor()
            
            # Drop application instance
            cursor.execute(f"DROP APPLICATION IF EXISTS {instance_name}")
            print(f"✅ Dropped application instance: {instance_name}")
            
            if not keep_package:
                # Drop application package
                cursor.execute(f"DROP APPLICATION PACKAGE IF EXISTS {self.package_name}")
                print(f"✅ Dropped application package: {self.package_name}")
            
            return True
        except Exception as e:
            print(f"❌ Cleanup failed: {str(e)}")
            return False
    
    def deploy_complete_app(self, local_app_dir, version="1.0.0", test_deployment=True):
        """Complete deployment workflow"""
        print(f"🚀 Starting deployment of Badge Scanner Native App v{version}")
        print("=" * 60)
        
        steps = [
            ("Create Application Package", lambda: self.create_application_package()),
            ("Upload Application Files", lambda: self.create_stage_and_upload(local_app_dir)),
            ("Create Application Version", lambda: self.create_application_version(version)),
            ("Create Application Instance", lambda: self.create_application_instance()),
        ]
        
        if test_deployment:
            steps.append(("Test Application", lambda: self.test_application()))
        
        success_count = 0
        for step_name, step_func in steps:
            print(f"\n📋 {step_name}...")
            if step_func():
                success_count += 1
            else:
                print(f"❌ Deployment failed at step: {step_name}")
                return False
        
        print(f"\n🎉 Deployment completed successfully!")
        print(f"   Steps completed: {success_count}/{len(steps)}")
        print(f"   Application package: {self.package_name}")
        print(f"   Application instance: {self.app_name}_INSTANCE")
        
        return True
    
    def close(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()

def load_connection_config(config_file):
    """Load Snowflake connection configuration"""
    if config_file and Path(config_file).exists():
        with open(config_file, 'r') as f:
            return json.load(f)
    else:
        # Try to load from environment variables
        return {
            'account': os.getenv('SNOWFLAKE_ACCOUNT'),
            'user': os.getenv('SNOWFLAKE_USER'),
            'password': os.getenv('SNOWFLAKE_PASSWORD'),
            'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH'),
            'database': os.getenv('SNOWFLAKE_DATABASE'),
            'schema': os.getenv('SNOWFLAKE_SCHEMA'),
            'role': os.getenv('SNOWFLAKE_ROLE')
        }

def validate_connection_config(config):
    """Validate connection configuration"""
    required_fields = ['account', 'user', 'password']
    missing_fields = [field for field in required_fields if not config.get(field)]
    
    if missing_fields:
        print(f"❌ Missing required connection parameters: {', '.join(missing_fields)}")
        return False
    
    return True

def create_deployment_package(source_dir, output_file):
    """Create deployment package as ZIP file"""
    print(f"📦 Creating deployment package: {output_file}")
    
    with zipfile.ZipFile(output_file, 'w', zipfile.ZIP_DEFLATED) as zipf:
        source_path = Path(source_dir)
        
        for file_path in source_path.rglob('*'):
            if file_path.is_file() and not any(part.startswith('.') for part in file_path.parts):
                arc_name = file_path.relative_to(source_path)
                zipf.write(file_path, arc_name)
                print(f"   Added: {arc_name}")
    
    print(f"✅ Deployment package created: {output_file}")
    return True

def main():
    """Main deployment function"""
    parser = argparse.ArgumentParser(description="Deploy Snowflake Native Badge Scanner App")
    parser.add_argument("--config", type=str, help="JSON config file with Snowflake connection parameters")
    parser.add_argument("--app-dir", type=str, default="native_app", help="Directory containing native app files")
    parser.add_argument("--version", type=str, default="1.0.0", help="Application version")
    parser.add_argument("--package-only", action="store_true", help="Only create deployment package")
    parser.add_argument("--no-test", action="store_true", help="Skip application testing")
    parser.add_argument("--cleanup", action="store_true", help="Clean up existing deployment")
    parser.add_argument("--instance-name", type=str, help="Custom application instance name")
    
    args = parser.parse_args()
    
    print("🏷️ Snowflake Native Badge Scanner - Deployment Tool")
    print("=" * 55)
    
    app_dir = Path(args.app_dir)
    if not app_dir.exists():
        print(f"❌ Application directory not found: {app_dir}")
        return 1
    
    # Create deployment package if requested
    if args.package_only:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        package_file = f"badge_scanner_native_app_{args.version}_{timestamp}.zip"
        
        if create_deployment_package(app_dir, package_file):
            print(f"🎉 Deployment package created: {package_file}")
            return 0
        else:
            print("❌ Failed to create deployment package")
            return 1
    
    # Load connection configuration
    connection_config = load_connection_config(args.config)
    
    if not validate_connection_config(connection_config):
        print("💡 Please provide connection parameters via:")
        print("   1. --config config.json file")
        print("   2. Environment variables (SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, etc.)")
        return 1
    
    # Initialize deployer
    deployer = SnowflakeNativeAppDeployer(connection_config)
    
    try:
        # Connect to Snowflake
        if not deployer.connect():
            return 1
        
        # Cleanup if requested
        if args.cleanup:
            print("🧹 Cleaning up existing deployment...")
            deployer.cleanup_deployment(args.instance_name, keep_package=False)
            print("✅ Cleanup completed")
            return 0
        
        # Deploy application
        success = deployer.deploy_complete_app(
            app_dir,
            version=args.version,
            test_deployment=not args.no_test
        )
        
        if success:
            print("\n🎯 Deployment Summary:")
            print(f"   ✅ Application Package: {deployer.package_name}")
            print(f"   ✅ Application Instance: {args.instance_name or deployer.app_name + '_INSTANCE'}")
            print(f"   ✅ Version: {args.version}")
            print("\n🚀 Your Badge Scanner Native App is ready to use!")
            return 0
        else:
            print("\n❌ Deployment failed")
            return 1
            
    except KeyboardInterrupt:
        print("\n⚠️  Deployment interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ Deployment error: {str(e)}")
        return 1
    finally:
        deployer.close()

if __name__ == "__main__":
    exit(main())
