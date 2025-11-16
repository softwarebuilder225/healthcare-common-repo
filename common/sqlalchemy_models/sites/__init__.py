# Import all site-related models to ensure they're registered with SQLAlchemy
# Import enums FIRST to avoid circular import issues
from .enums import (
    OrganizationType,
    MediaType,
    SiteStatus,
    QuestionFormFieldType,
    QuestionDataType
    )

from .site import (
    KitsaSite, 
    KitsaSiteNameLocation, 
    KitsaCtGovSiteMapping, 
    SiteMedia, 
    OrganizationSiteAssociation
)

from .metrics import (
    SiteStatistics
)

from .helpers import (
    SiteConditions,
    SiteSponsors,
    FeaturedSite
)

from .site_data import (
    SiteDataQuestionGroups,
    SiteDataQuestionRegistry,
    SiteDataAnswerRegistry,
    SiteDataCtGovTrials,
    SiteDataGoogleMaps,
    SiteDataPublicSource
)

from .curation import (
    CurationStatus,
    CurationVerificationStatus,
    SiteCurationTeamRole,
    SiteCurationMaster,
    SiteCurationName,
    SiteCurationMerge,
    SiteCurationLocation,
    SiteCurationCoordinates,
    SiteCurationVisibility,
    SiteCurationTeamMember
)

__all__ = [
    # Site models
    'KitsaSite', 'KitsaSiteNameLocation', 'KitsaCtGovSiteMapping', 'SiteMedia', 'OrganizationSiteAssociation',
    # Site data models
    'SiteDataQuestionGroups', 'SiteDataQuestionRegistry', 'SiteDataAnswerRegistry', 'SiteDataCtGovTrials', 'SiteDataGoogleMaps', 'SiteDataPublicSource',
    # Metrics models
    'SiteStatistics',
    # Helper models
    'SiteConditions', 'SiteSponsors', 'FeaturedSite',
    # Curation models
    'CurationStatus', 'CurationVerificationStatus', 'SiteCurationTeamRole',
    'SiteCurationMaster', 'SiteCurationName', 'SiteCurationMerge', 
    'SiteCurationLocation', 'SiteCurationCoordinates', 'SiteCurationVisibility',
    'SiteCurationTeamMember',
    # Enums
    'OrganizationType', 'MediaType', 'SiteStatus', 'QuestionFormFieldType', 'QuestionDataType'
]