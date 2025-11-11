# Import all smart match-related models to ensure they're registered with SQLAlchemy

from .smart_match import (
    SmartMatch,
    SmartMatchDetails,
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
    MyPreScreeningTrialInfo,
    MyPreScreeningEligibilitiesWeight
)

__all__ = [
    # Smart Match models
    'SmartMatch',
    'SmartMatchDetails',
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
    'MyPreScreeningTrialInfo',
    'MyPreScreeningEligibilitiesWeight'
]
