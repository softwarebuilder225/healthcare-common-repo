from constructs import Construct
import json
from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_sns as _sns,
    aws_ssm as _ssm   
)

class common_stack(Stack):

    def __init__(self, 
                 scope: Construct, 
                 construct_id: str,
                 project_name: str,                 
                 stage: str,                 
                 **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # -------------------------------------------------------------
        # Code for Lambda Layers
        # -------------------------------------------------------------


        # 1. Lambda Layer for accessing PostGreSQL Libraries
        layer_pglib = _lambda.LayerVersion(self, project_name+'-pglib-layer',
                  layer_version_name= project_name+'-pglib-layer',
                  code = _lambda.AssetCode('_common_code/pglib'),
                  compatible_runtimes = [_lambda.Runtime.PYTHON_3_11],
        )

        # 1. Lambda Layer for accessing PostGreSQL Utilities
        layer_pgutil = _lambda.LayerVersion(self, project_name+'-pgutil-layer',
                  layer_version_name= project_name+'-pgutil-layer',
                  code = _lambda.AssetCode('_common_code/util_pg'),
                  compatible_runtimes = [_lambda.Runtime.PYTHON_3_11],
        )   

        # 3. Lambda Layer for pgvector Library
        layer_pgvector = _lambda.LayerVersion(self, project_name+'-pgvector-layer',
                  layer_version_name= project_name+'-pgvector-layer',
                  code = _lambda.AssetCode('_common_code/pgvector'),
                  compatible_runtimes = [_lambda.Runtime.PYTHON_3_11],
        )   

        # 4. Lambda Layer for mlutil Library
        layer_mlutil = _lambda.LayerVersion(self, project_name+'-mlutil-layer',
                  layer_version_name= project_name+'-mlutil-layer',
                  code = _lambda.AssetCode('_common_code/util_ml'),
                  compatible_runtimes = [_lambda.Runtime.PYTHON_3_11],
        )   

        # 5. SNS Topic for Publishing Error Messages
        sns_topic_error_arn = _sns.Topic(self, project_name+"-sns-topic-error-arn",
            display_name = project_name+"-error-topic",
            topic_name = project_name+"-error-topic"
        )

        # 6. SNS Topic for Publishing Success Messages
        sns_topic_success_arn = _sns.Topic(self, project_name+"-sns-topic-success-arn",
            display_name = project_name+"-success-topic",
            topic_name = project_name+"-success-topic"
        )


        _ssm.StringParameter(self, 
                            project_name+'-pglib-layer-ssm-param',
                            description= 'pglib Layer Arn for Project:'+ project_name + ', Stage:'+ stage,
                            parameter_name= '/'+ project_name+ '/'+ stage + '/cdk/layer_pglib',
                            string_value= layer_pglib.layer_version_arn,
                            tier= _ssm.ParameterTier.STANDARD)

        _ssm.StringParameter(self, 
                            project_name+'-pgutil-layer-ssm-param',
                            description= 'pgutil Layer Arn for Project:'+ project_name + ', Stage:'+ stage,
                            parameter_name= '/'+ project_name+ '/'+ stage + '/cdk/layer_pgutil',
                            string_value= layer_pgutil.layer_version_arn,
                            tier= _ssm.ParameterTier.STANDARD)
        

        _ssm.StringParameter(self, 
                            project_name+'-pgvector-layer-ssm-param',
                            description= 'PgVector Layer Arn for Project:'+ project_name + ', Stage:'+ stage,
                            parameter_name= '/'+ project_name+ '/'+ stage + '/cdk/layer_pgvector',
                            string_value= layer_pgvector.layer_version_arn,
                            tier= _ssm.ParameterTier.STANDARD)


        _ssm.StringParameter(self, 
                            project_name+'-mlutil-layer-ssm-param',
                            description= 'ML Util Layer Arn for Project:'+ project_name + ', Stage:'+ stage,
                            parameter_name= '/'+ project_name+ '/'+ stage + '/cdk/layer_mlutil',
                            string_value= layer_mlutil.layer_version_arn,
                            tier= _ssm.ParameterTier.STANDARD)
        

        _ssm.StringParameter(self, 
                            project_name+'-sns-topic-error-arn-ssm-param',
                            description= 'SNS Topic for Error Messages for Project:'+ project_name + ', Stage:'+ stage,
                            parameter_name= '/'+ project_name + '/' + stage + '/cdk/sns_topic_error_arn',
                            string_value= sns_topic_error_arn.topic_arn,
                            tier= _ssm.ParameterTier.STANDARD)
        
        _ssm.StringParameter(self, 
                            project_name+'-sns-topic-success-arn-ssm-param',
                            description= 'SNS Topic for Success Messages for Project:'+ project_name + ', Stage:'+ stage,
                            parameter_name= '/'+ project_name + '/' + stage + '/cdk/sns_topic_success_arn',
                            string_value= sns_topic_success_arn.topic_arn,
                            tier= _ssm.ParameterTier.STANDARD)
        