# Import all smart match-related models to ensure they're registered with SQLAlchemy

from .smart_match import (
    SmartMatch,
    SmartMatchDetails,
    SmartMatchJobs,
    SmartMatchRelevantInfo,
    SmartMatchStatus,
    SmartMatchFacility,
    LlmResults,
    SmartMatchInterimLocalCode,
    SmartMatchInterimGlobalCode,
    SmartMatchTrialVolunteerDetails
)

from .ie import (
    IESource,
    KitsaIESplit,
    IEQueryMapping,
    QueryRegistry,
    IEInterimGlobalCode,
    IEInterimLocalCode,
    IEQueryRegistryEmbeddings
)

from .pre_screening import (
    MyPreScreening,
    PreScreeningTrialInfo,
    PreScreeningEligibilitiesWeight,
    PreScreeningStudies)

__all__ = [
    # Smart Match models
    'SmartMatch',
    'SmartMatchDetails',
    'SmartMatchJobs',
    'SmartMatchRelevantInfo',
    'SmartMatchStatus',
    'SmartMatchFacility',
    'LlmResults',
    'SmartMatchInterimLocalCode',
    'SmartMatchInterimGlobalCode',
    'SmartMatchTrialVolunteerDetails',
    # IE (Inclusion/Exclusion) models
    'IESource',
    'KitsaIESplit',
    'IEQueryMapping',
    'QueryRegistry',
    'IEInterimGlobalCode',
    'IEInterimLocalCode',
    'IEQueryRegistryEmbeddings',
    # Pre-Screening models
    'MyPreScreening',
    'PreScreeningTrialInfo',
    'PreScreeningEligibilitiesWeight',
    'PreScreeningStudies'
]
